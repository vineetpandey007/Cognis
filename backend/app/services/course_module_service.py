from sqlalchemy.orm import Session
from app.models.entities import Course, CourseModule

COURSE_MODULES = {
    "Applied Data Analytics & SQL Mastery": [
        ("SQL Foundations", "Learn relational data concepts, SELECT queries, and basic filtering."),
        ("Filtering and Aggregation", "Use WHERE, GROUP BY, and aggregate functions to summarize data."),
        ("Joining Relational Tables", "Combine related datasets with common SQL join patterns."),
        ("Data Wrangling with Pandas", "Clean, transform, and validate data using Pandas."),
        ("Building KPI Dashboards", "Create dashboards that communicate operational performance."),
        ("Communicating Analytics Insights", "Turn analysis into clear, actionable recommendations."),
    ],
    "Enterprise AI & Predictive Modeling": [
        ("Predictive Modeling Foundations", "Understand predictive workflows, problem framing, and data inputs."),
        ("Data Preparation", "Prepare datasets and handle missing values, categorical data, and outliers."),
        ("Feature Engineering", "Construct useful model features and prevent data leakage."),
        ("Supervised Learning", "Train regression and classification models on labeled data."),
        ("Model Evaluation", "Evaluate models with metrics suited to the business problem."),
        ("Model Interpretation", "Explain predictions and assess feature contributions."),
        ("Production Analytics Pipelines", "Organize repeatable model training and inference workflows."),
        ("Monitoring and Responsible AI", "Monitor model quality and identify fairness or drift concerns."),
    ],
}


def backfill_course_modules(db: Session) -> None:
    for course in db.query(Course).all():
        module_content = COURSE_MODULES.get(course.title, [])
        existing_numbers = {
            number
            for (number,) in db.query(CourseModule.module_number)
            .filter(CourseModule.course_id == course.course_id)
            .all()
        }
        db.add_all(
            CourseModule(
                course_id=course.course_id,
                module_number=number,
                title=title,
                content_summary=summary,
            )
            for number, (title, summary) in enumerate(module_content, start=1)
            if number not in existing_numbers
        )
