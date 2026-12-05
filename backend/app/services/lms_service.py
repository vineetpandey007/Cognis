import json
from datetime import datetime, timezone
from fastapi import HTTPException, status
from sqlalchemy import func, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.models.entities import Enrollment, Course, QuizQuestion, TelemetryEvent

QUIZ_QUESTIONS = {
    "data analytics": [
        ("Which SQL clause filters rows before grouping?", ["HAVING", "WHERE", "ORDER BY", "LIMIT"], 1),
        ("Which aggregate counts every row, including rows with NULL values?", ["COUNT(*)", "COUNT(column)", "SUM(column)", "AVG(column)"], 0),
        ("What does a LEFT JOIN preserve from its left table?", ["Only matching rows", "Every left-table row", "Only unmatched rows", "One row total"], 1),
    ],
    "applied ai": [
        ("What distinguishes supervised learning?", ["It learns from labeled examples", "It never uses training data", "It requires no objective", "It only groups unlabeled items"], 0),
        ("How is precision calculated for a binary classifier?", ["TP / (TP + FP)", "TP / (TP + FN)", "TN / (TN + FP)", "(TP + TN) / all"], 0),
        ("What is a common sign of overfitting?", ["Strong training results but poor unseen-data results", "Equal performance on all data", "No learned patterns", "Lower training loss after deployment"], 0),
    ],
    "default": [
        ("Why should an analytics result be validated before sharing?", ["To confirm it answers the question accurately", "To increase the number of charts", "To remove all source data", "To avoid documenting assumptions"], 0),
        ("What is the purpose of a train/test split in predictive modeling?", ["Estimate performance on unseen data", "Make training labels unnecessary", "Guarantee perfect accuracy", "Replace data cleaning"], 0),
        ("Which practice most improves the reproducibility of an analysis?", ["Record data sources and transformation steps", "Change filters between runs", "Round all inputs immediately", "Keep assumptions undocumented"], 0),
    ],
}


def _quiz_questions_for_course(course: Course) -> list[tuple[str, list[str], int]]:
    domain = course.domain.lower()
    if "analytics" in domain or "sql" in domain:
        return QUIZ_QUESTIONS["data analytics"]
    if "ai" in domain or "predict" in domain:
        return QUIZ_QUESTIONS["applied ai"]
    return QUIZ_QUESTIONS["default"]


def backfill_quiz_questions(db: Session) -> None:
    for course in db.query(Course).all():
        existing = db.query(QuizQuestion).filter(QuizQuestion.course_id == course.course_id).all()
        prompts = {question.prompt for question in existing}
        missing = max(0, 3 - len(existing))
        for prompt, options, correct_index in _quiz_questions_for_course(course):
            if missing == 0:
                break
            if prompt in prompts:
                continue
            try:
                with db.begin_nested():
                    db.add(
                        QuizQuestion(
                            course_id=course.course_id,
                            prompt=prompt,
                            options_json=json.dumps(options),
                            correct_index=correct_index,
                        )
                    )
                    db.flush()
            except IntegrityError:
                pass
            prompts.add(prompt)
            missing -= 1


def get_quiz_questions(db: Session, user_id: int, course_id: int) -> list[dict]:
    if not db.query(Enrollment).filter(
        Enrollment.user_id == user_id,
        Enrollment.course_id == course_id,
    ).first():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Enrollment not found")
    questions = (
        db.query(QuizQuestion)
        .filter(QuizQuestion.course_id == course_id)
        .order_by(QuizQuestion.question_id)
        .all()
    )
    return [
        {
            "question_id": question.question_id,
            "course_id": question.course_id,
            "prompt": question.prompt,
            "options": json.loads(question.options_json),
        }
        for question in questions
    ]


def _evaluate_auto_promotion(enrollment: Enrollment, course: Course, modules_completed: int | None = None) -> str | None:
    completion_pct = ((modules_completed if modules_completed is not None else enrollment.modules_completed) / max(course.total_modules, 1)) * 100.0
    if (
        completion_pct >= 80.0
        and enrollment.avg_quiz_score >= 75.0
        and enrollment.crm_stage in ("Enrolled", "Screening")
    ):
        return "Interview_Ready"
    if completion_pct >= 40.0 and enrollment.crm_stage == "Enrolled":
        return "Screening"
    return None


def complete_module(db: Session, user_id: int, course_id: int, module_number: int) -> Enrollment:
    enrollment = (
        db.query(Enrollment)
        .filter(Enrollment.user_id == user_id, Enrollment.course_id == course_id)
        .first()
    )
    if not enrollment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Enrollment not found")

    course = db.query(Course).filter(Course.course_id == course_id).first()
    if not course or module_number > course.total_modules:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid module number")

    if module_number <= enrollment.modules_completed:
        return enrollment
    if module_number != enrollment.modules_completed + 1:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Modules must be completed sequentially")

    promoted_stage = _evaluate_auto_promotion(enrollment, course, module_number)
    result = db.execute(
        update(Enrollment)
        .where(
            Enrollment.enrollment_id == enrollment.enrollment_id,
            Enrollment.modules_completed == module_number - 1,
        )
        .values(
            {
                Enrollment.modules_completed: module_number,
                Enrollment.last_active: datetime.now(timezone.utc),
                Enrollment.crm_stage: promoted_stage or enrollment.crm_stage,
            }
        )
    )
    if result.rowcount != 1:
        db.refresh(enrollment)
        if enrollment.modules_completed >= module_number:
            return enrollment
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Modules must be completed sequentially")

    db.add(
        TelemetryEvent(
            user_id=user_id,
            course_id=course_id,
            event_type="module_complete",
            metric_value=float(module_number),
        )
    )
    if promoted_stage:
        db.add(
            TelemetryEvent(
                user_id=user_id,
                course_id=course_id,
                event_type="crm_stage_change",
                metric_value=1.0,
            )
        )

    db.commit()
    db.refresh(enrollment)
    return enrollment


def submit_quiz(db: Session, user_id: int, course_id: int, answers: dict[int, int]) -> Enrollment:
    enrollment = (
        db.query(Enrollment)
        .filter(Enrollment.user_id == user_id, Enrollment.course_id == course_id)
        .first()
    )
    if not enrollment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Enrollment not found")

    course = db.query(Course).filter(Course.course_id == course_id).first()
    questions = (
        db.query(QuizQuestion)
        .filter(QuizQuestion.course_id == course_id)
        .order_by(QuizQuestion.question_id)
        .all()
    )
    if not questions:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Quiz questions are not available")
    if set(answers) != {question.question_id for question in questions}:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Answers must include exactly the quiz question IDs")
    if any(
        selected_index < 0 or selected_index >= len(json.loads(question.options_json))
        for question in questions
        for selected_index in [answers[question.question_id]]
    ):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Selected answer index is out of range")

    score = round(
        sum(answers[question.question_id] == question.correct_index for question in questions)
        / len(questions)
        * 100.0,
        1,
    )
    db.execute(
        update(Enrollment)
        .where(Enrollment.enrollment_id == enrollment.enrollment_id)
        .values(
            quizzes_taken=Enrollment.quizzes_taken + 1,
            avg_quiz_score=func.round(
                ((Enrollment.avg_quiz_score * Enrollment.quizzes_taken) + score)
                / (Enrollment.quizzes_taken + 1),
                2,
            ),
            last_active=datetime.now(timezone.utc),
        )
    )
    db.refresh(enrollment)

    promoted_stage = _evaluate_auto_promotion(enrollment, course)
    if promoted_stage:
        enrollment.crm_stage = promoted_stage

    db.add(
        TelemetryEvent(
            user_id=user_id,
            course_id=course_id,
            event_type="quiz_submit",
            metric_value=score,
        )
    )
    if promoted_stage:
        db.add(
            TelemetryEvent(
                user_id=user_id,
                course_id=course_id,
                event_type="crm_stage_change",
                metric_value=1.0,
            )
        )

    db.commit()
    db.refresh(enrollment)
    return enrollment
