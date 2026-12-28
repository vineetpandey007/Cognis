import { useEffect, useRef, useState } from 'react';
import api from '../api/client';
import { AnimatePresence, motion, RevealCard } from '../components/MotionPrimitives';

export default function StudentPortalPage() {
  const [courses, setCourses] = useState([]);
  const [coursesLoading, setCoursesLoading] = useState(true);
  const [coursesError, setCoursesError] = useState('');
  const [toast, setToast] = useState('');
  const [completingCourses, setCompletingCourses] = useState(new Set());
  const completingCourseIds = useRef(new Set());
  const [quiz, setQuiz] = useState(null);
  const [quizLoading, setQuizLoading] = useState(false);
  const quizPanelRef = useRef(null);
  const quizTriggerRef = useRef(null);
  const quizRequestId = useRef(0);

  const loadCourses = async () => {
    try {
      const { data } = await api.get('/lms/my-courses');
      setCourses(data);
      setCoursesError('');
    } catch (error) {
      setCoursesError(error.response?.data?.detail || 'Could not load your learning tracks. Please try again.');
      throw error;
    } finally {
      setCoursesLoading(false);
    }
  };

  useEffect(() => {
    loadCourses().catch(() => {});
  }, []);

  useEffect(() => {
    if (quiz) quizPanelRef.current?.focus();
  }, [quiz?.course?.course_id]);

  const notify = (msg) => {
    setToast(msg);
    setTimeout(() => setToast(''), 3500);
  };

  const handleNextModule = async (course) => {
    if (completingCourseIds.current.has(course.enrollment_id)) return;
    completingCourseIds.current.add(course.enrollment_id);
    setCompletingCourses(new Set(completingCourseIds.current));
    const nextMod = Math.min(course.modules_completed + 1, course.total_modules);
    try {
      const { data } = await api.post('/lms/complete-module', { course_id: course.course_id, module_number: nextMod });
      notify(`Module ${nextMod} completed! Current CRM Stage: ${data.crm_stage}`);
      await loadCourses();
    } finally {
      completingCourseIds.current.delete(course.enrollment_id);
      setCompletingCourses(new Set(completingCourseIds.current));
    }
  };

  const closeQuiz = () => {
    quizRequestId.current += 1;
    setQuiz(null);
    setQuizLoading(false);
    quizTriggerRef.current?.focus();
  };

  const handleQuickQuiz = async (course, trigger = quizTriggerRef.current) => {
    const requestId = ++quizRequestId.current;
    quizTriggerRef.current = trigger;
    setQuiz({ course, questions: null, answers: {}, error: '', submitting: false, result: null });
    setQuizLoading(true);
    try {
      const { data } = await api.get(`/lms/courses/${course.course_id}/quiz`);
      if (requestId === quizRequestId.current) {
        setQuiz((current) => ({ ...current, questions: data }));
      }
    } catch (error) {
      if (requestId === quizRequestId.current) {
        setQuiz((current) => ({
          ...current,
          error: error.response?.data?.detail || 'Could not load the quiz. Please try again.',
        }));
      }
    } finally {
      if (requestId === quizRequestId.current) setQuizLoading(false);
    }
  };

  const handleQuizSubmit = async (event) => {
    event.preventDefault();
    setQuiz((current) => ({ ...current, submitting: true, error: '' }));
    try {
      const { data } = await api.post('/lms/submit-quiz', {
        course_id: quiz.course.course_id,
        answers: quiz.answers,
      });
      setQuiz((current) => ({ ...current, submitting: false, result: data }));
      notify(`Assessment submitted. New quiz average: ${data.avg_quiz_score}%.`);
    } catch (error) {
      const detail = error.response?.data?.detail;
      setQuiz((current) => ({
        ...current,
        submitting: false,
        error: typeof detail === 'string' ? detail : 'Could not submit the quiz. Please try again.',
      }));
      return;
    }

    try {
      await loadCourses();
    } catch {
      notify('Assessment submitted, but course progress could not be refreshed.');
    }
  };

  return (
    <div className="max-w-5xl mx-auto p-6 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-2xl font-bold">My Learning Tracks</h2>
          <p className="text-sm text-slate-400">Reach &ge;80% completion &amp; &ge;75% quiz average for automatic Interview_Ready promotion</p>
        </div>
        <AnimatePresence>
          {toast && (
            <motion.div
              className="glass-pane text-xs px-3.5 py-2 rounded-lg border border-emerald-500/40 text-emerald-300"
              initial={{ opacity: 0, y: -6 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              transition={{ duration: 0.18 }}
            >
              {toast}
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      {coursesLoading ? (
        <p className="text-sm text-slate-300" role="status">Loading your learning tracks...</p>
      ) : coursesError ? (
        <p className="text-sm text-rose-300" role="alert">{coursesError}</p>
      ) : courses.length === 0 ? (
        <div className="glass-pane rounded-xl border border-slate-800 bg-slate-900 p-6 text-center">
          <h3 className="font-semibold text-white">No learning tracks yet</h3>
          <p className="mt-2 text-sm text-slate-400">Your enrolled courses will appear here when they are available.</p>
        </div>
      ) : (
      <div className="grid md:grid-cols-2 gap-6">
        {courses.map((c) => (
          <RevealCard as="article" key={c.enrollment_id} index={c.enrollment_id} className="glass-pane rounded-xl border border-slate-800 bg-slate-900 p-6 space-y-4">
            <div className="flex justify-between items-start gap-3">
              <div>
                <span className="text-xs font-semibold text-cyan-400 uppercase tracking-wider">{c.domain}</span>
                <h3 className="text-lg font-semibold mt-1 text-white">{c.course_title}</h3>
              </div>
              <span className="text-xs px-2.5 py-1 rounded-full bg-emerald-500/10 text-emerald-300 border border-emerald-500/30 whitespace-nowrap">
                {c.crm_stage}
              </span>
            </div>

            <div className="text-sm text-slate-300">
              Progress: <span className="font-semibold text-white">{c.modules_completed}/{c.total_modules}</span> modules ({c.completion_pct}%) · Quiz Avg: <span className="font-semibold text-cyan-300">{c.avg_quiz_score}%</span>
            </div>

            <div className="w-full bg-slate-800 h-2.5 rounded-full overflow-hidden">
              <div className="bg-gradient-to-r from-cyan-500 to-emerald-400 h-full transition-all" style={{ width: `${c.completion_pct}%` }} />
            </div>

            {c.modules[c.modules_completed] && (
              <div className="rounded-lg bg-slate-800/60 p-4">
                <h4 className="text-sm font-semibold text-white">
                  Module {c.modules[c.modules_completed].module_number}: {c.modules[c.modules_completed].title}
                </h4>
                <p className="mt-1 text-sm text-white/90">{c.modules[c.modules_completed].content_summary}</p>
              </div>
            )}

            <div className="flex gap-3 pt-2">
              <button
                onClick={() => handleNextModule(c)}
                disabled={c.modules_completed >= c.total_modules || completingCourses.has(c.enrollment_id)}
                className="px-4 py-2 rounded-lg bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-semibold text-xs disabled:opacity-40"
              >
                {c.modules_completed >= c.total_modules ? 'All Modules Completed' : `Complete Module ${c.modules_completed + 1}`}
              </button>
              <button
                onClick={(event) => handleQuickQuiz(c, event.currentTarget)}
                disabled={quiz?.submitting}
                className="px-4 py-2 rounded-lg border border-slate-700 hover:bg-slate-800 text-xs font-medium disabled:opacity-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400 focus-visible:ring-offset-2 focus-visible:ring-offset-slate-900"
              >
                Take Assessment Quiz
              </button>
            </div>
          </RevealCard>
        ))}
      </div>
      )}

      <AnimatePresence>
      {quiz && (
        <motion.section
          ref={quizPanelRef}
          tabIndex="-1"
          aria-labelledby="quiz-title"
          className="rounded-xl border border-slate-700 bg-slate-900 p-6 space-y-5 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          exit={{ opacity: 0, y: 12 }}
          transition={{ duration: 0.22 }}
        >
          <div className="flex items-start justify-between gap-4">
            <h3 id="quiz-title" className="text-xl font-semibold text-white">
              {quiz.course.course_title} assessment
            </h3>
            <button
              type="button"
              onClick={closeQuiz}
              disabled={quiz.submitting}
              className="px-3 py-1.5 rounded-lg border border-slate-600 text-slate-200 text-sm hover:bg-slate-800 disabled:opacity-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
            >
              Close
            </button>
          </div>

          {quizLoading && (
            <p className="text-sm text-slate-300" role="status">Loading quiz questions...</p>
          )}
          {quiz.error && (
            <div className="space-y-3" role="alert">
              <p className="text-sm text-rose-300">{quiz.error}</p>
              {!quiz.questions && (
                <button
                  type="button"
                  onClick={() => handleQuickQuiz(quiz.course)}
                  className="text-sm font-semibold text-cyan-300 underline underline-offset-4 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
                >
                  Retry loading quiz
                </button>
              )}
            </div>
          )}

          {quiz.result ? (
            <p className="text-sm text-emerald-300" role="status">
              Assessment submitted. Your updated quiz average is {quiz.result.avg_quiz_score}%.
            </p>
          ) : quiz.questions && (
            <form onSubmit={handleQuizSubmit} className="space-y-5">
              {quiz.questions.map((question, questionIndex) => (
                <fieldset key={question.question_id} className="space-y-3">
                  <legend className="font-medium text-slate-100">
                    {questionIndex + 1}. {question.prompt}
                  </legend>
                  <div className="grid gap-2 sm:grid-cols-2">
                    {question.options.map((option, optionIndex) => (
                      <label
                        key={optionIndex}
                        className="flex cursor-pointer items-start gap-3 rounded-lg border border-slate-700 p-3 text-sm text-slate-200 hover:bg-slate-800 focus-within:ring-2 focus-within:ring-cyan-400"
                      >
                        <input
                          type="radio"
                          name={`question-${question.question_id}`}
                          value={optionIndex}
                          checked={quiz.answers[question.question_id] === optionIndex}
                          onChange={() => setQuiz((current) => ({
                            ...current,
                            answers: { ...current.answers, [question.question_id]: optionIndex },
                          }))}
                          required
                          disabled={quiz.submitting}
                          className="mt-0.5 accent-cyan-400"
                        />
                        <span>{option}</span>
                      </label>
                    ))}
                  </div>
                </fieldset>
              ))}
              <div className="flex flex-wrap items-center gap-3">
                <button
                  type="submit"
                  disabled={quiz.submitting}
                  className="px-4 py-2 rounded-lg bg-cyan-500 text-slate-950 text-sm font-semibold hover:bg-cyan-400 disabled:opacity-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-cyan-300 focus-visible:ring-offset-2 focus-visible:ring-offset-slate-900"
                >
                  {quiz.submitting ? 'Submitting...' : 'Submit answers'}
                </button>
                {quiz.submitting && <span className="text-sm text-slate-300" role="status">Submitting your answers...</span>}
              </div>
            </form>
          )}
        </motion.section>
      )}
      </AnimatePresence>
    </div>
  );
}
