import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';

const tracks = [
  {
    title: 'Applied Data Analytics & SQL Mastery',
    domain: 'Data Analytics',
    level: 'Applied',
    modules: 6,
    description: 'End-to-end SQL querying, Pandas data wrangling, and executive KPI dashboarding.',
  },
  {
    title: 'Enterprise AI & Predictive Modeling',
    domain: 'Applied AI',
    level: 'Applied',
    modules: 8,
    description: 'Feature engineering, model evaluation, and production analytics pipelines.',
  },
];

const questions = [
  {
    q: 'How does email verification work?',
    a: 'Register with your email and Cognis sends a one-time verification code. Check your Spam or Junk folder if it does not arrive. Resend controls honor a cooldown so you are not sent repeated codes too quickly.',
  },
  {
    q: 'Can I sign in with a password or a one-time code?',
    a: 'Yes. Choose Password or Login OTP on the sign-in page. If you forget your password, request a reset code from the Forgot password flow and use it to set a new password.',
  },
  {
    q: 'What is the difference between Learner and Analyst / Admin access?',
    a: 'Learners use the learning portal. Analyst and Admin accounts can access analytics and CRM tools. Cognis checks your assigned role before granting access.',
  },
  {
    q: 'How does Cognis handle learner data?',
    a: 'Account information, learning progress, and quiz telemetry are stored for platform operation and reporting. Private learner records are available only in authorized portals. Contact cognislms@duck.com with privacy questions.',
  },
];

function Arrow({ className = '' }) {
  return <span aria-hidden="true" className={className}>↗</span>;
}

function PortalPreview() {
  return (
    <div className="portal-preview" aria-label="Illustrative Cognis portal interface preview">
      <div className="preview-topbar">
        <span className="preview-brand">Cognis<span>.</span></span>
        <span className="preview-pill">LEARNER PORTAL</span>
        <span className="preview-avatar" aria-hidden="true">C</span>
      </div>
      <div className="preview-content">
        <div className="preview-greeting">
          <div><span className="preview-kicker">YOUR WORKSPACE</span><strong>Learning, in motion.</strong></div>
          <span className="preview-action">View tracks <Arrow /></span>
        </div>
        <div className="preview-course">
          <div className="preview-course-icon" aria-hidden="true">01</div>
          <div className="preview-course-copy"><small>DATA ANALYTICS</small><strong>Applied Data Analytics &amp; SQL Mastery</strong><span>Modules · Assessments · Progress</span></div>
          <span className="preview-course-arrow" aria-hidden="true">→</span>
        </div>
        <div className="preview-bottom">
          <div className="preview-stat"><span>LEARNING SIGNAL</span><strong>Quiz telemetry</strong></div>
          <div className="preview-spark" aria-hidden="true"><i /><i /><i /><i /><i /><i /><i /><i /><i /><i /><i /><i /></div>
          <span className="preview-live"><i /> Synced</span>
        </div>
      </div>
      <div className="preview-caption"><span>COGNIS PLATFORM</span><span>LEARN · MEASURE · PROGRESS</span></div>
    </div>
  );
}

function AnalyticsMock() {
  return (
    <div className="analytics-mock" aria-label="Illustration of learning telemetry, CRM stages, and BI reporting">
      <div className="mock-heading"><span>LEARNING SIGNALS</span><span>ILLUSTRATIVE WORKFLOW</span></div>
      <div className="signal-row"><span className="signal-dot" /><span>Quiz attempt</span><span className="signal-code">score · time-on-task</span><Arrow /></div>
      <div className="signal-row"><span className="signal-dot" /><span>Skill diagnostic</span><span className="signal-code">performance trend</span><Arrow /></div>
      <div className="pipeline-row"><span>ENROLLED</span><b>→</b><span>SCREENING</span><b>→</b><span>INTERVIEW READY</span></div>
      <div className="mock-chart" aria-hidden="true">
        {[30, 45, 37, 64, 50, 78, 60, 92, 70, 84, 55, 74, 62, 100, 79, 91].map((height, index) => <i key={index} style={{ height: `${height}%` }} />)}
      </div>
      <div className="mock-chart-labels"><span>ACTIVITY</span><span>COHORT VIEW</span><span>PRIVATE DATA · AUTHORIZED ACCESS</span></div>
    </div>
  );
}

function SectionTitle({ overline, title, copy, id }) {
  return (
    <div className="section-title">
      <span className="eyebrow">{overline}</span>
      <h2 id={id}>{title}</h2>
      {copy && <p>{copy}</p>}
    </div>
  );
}

function HomePage() {
  const { user } = useAuth();
  const [openQuestion, setOpenQuestion] = useState(0);
  const primaryPath = user ? (user.role === 'analyst_admin' ? '/analytics' : '/learn') : '/login?tab=register';

  return (
    <main id="main-content" className="home-page">
      <section className="home-hero navigation-and-wallet-hero-root" aria-label="Cognis introduction">
        <div className="hero-copy">
          <span className="eyebrow hero-label"><i /> LEARNING, CONNECTED TO OUTCOMES</span>
          <h1>Learning that moves <em>forward.</em></h1>
          <p>Cognis connects structured learning tracks and quiz telemetry to automated CRM progression and clear BI reporting.</p>
          <div className="hero-actions">
            <Link className="button button-primary" to={primaryPath}>{user ? 'Open dashboard' : 'Create account'} <Arrow /></Link>
            {!user && <Link className="button button-secondary" to="/login?tab=password">Sign in</Link>}
          </div>
          {!user && <Link className="micro-link" to="/login?tab=otp">Sign in with OTP <Arrow /></Link>}
        </div>
        <PortalPreview />
        <div className="hero-footnote"><span>ONE CONTINUOUS LEARNING WORKFLOW</span><span>01 — 18</span></div>
      </section>

      <section id="overview" className="content-section overview-section explore-ethereum-root" aria-label="What is Cognis">
        <SectionTitle overline="01 / THE PLATFORM" title="From course delivery to measurable progress." copy="Learning data should do more than sit in a report. Cognis brings the learner experience, assessment signals, lifecycle progression, and business intelligence into one connected flow." />
        <div className="overview-grid">
          <article className="overview-card"><span>01</span><h3>Deliver learning</h3><p>Organize courses, modules, and assessments into clear learning tracks.</p></article>
          <article className="overview-card"><span>02</span><h3>Understand performance</h3><p>Turn quiz attempts, scores, and time-on-task into useful skill signals.</p></article>
          <article className="overview-card"><span>03</span><h3>Move with evidence</h3><p>Connect progress thresholds to CRM stages and BI views for authorized teams.</p></article>
        </div>
      </section>

      <section id="how-it-works" className="content-section flow-section send-receive-and-swap-root" aria-label="How Cognis works">
        <SectionTitle overline="02 / A CLEAR PATH" title="One flow. No manual handoffs." copy="Each step feeds the next, so learners can focus on the work and teams can act on current signals." />
        <div className="flow-steps">
          <article><span>01</span><h3>Register &amp; verify</h3><p>Create an account and confirm your email with a one-time code.</p><span className="flow-arrow" aria-hidden="true">→</span></article>
          <article><span>02</span><h3>Learn &amp; assess</h3><p>Complete track modules and take quizzes that capture learning telemetry.</p><span className="flow-arrow" aria-hidden="true">→</span></article>
          <article><span>03</span><h3>Progress automatically</h3><p>Learning signals update CRM stages and flow into BI reporting.</p><span className="flow-arrow" aria-hidden="true">→</span></article>
        </div>
      </section>

      <section className="content-section capability-section wallet-capabilities-root" aria-label="Platform capabilities">
        <SectionTitle overline="03 / BUILT INTO THE PLATFORM" title="The parts work better together." />
        <div className="capability-grid">
          <article><span className="capability-mark">01</span><h3>Role-based portals</h3><p>Purpose-built learner and Analyst / Admin experiences, protected by role checks.</p></article>
          <article><span className="capability-mark">02</span><h3>Email OTP</h3><p>Brevo transactional email supports account verification and passwordless access.</p></article>
          <article><span className="capability-mark">03</span><h3>Live quiz telemetry</h3><p>Capture assessment outcomes and learning activity as they happen.</p></article>
          <article><span className="capability-mark">04</span><h3>Automated progression</h3><p>Use learning progress to move records through lifecycle stages.</p></article>
        </div>
      </section>

      <section id="tracks" className="content-section tracks-section nft-experience-root" aria-label="Learning tracks">
        <SectionTitle overline="04 / LEARNING TRACKS" title="Start with a track. Build practical momentum." copy="Explore the learning tracks currently configured for Cognis. Your enrolled tracks and progress appear in your learner portal." />
        <div className="track-grid">
          {tracks.map((track, index) => (
            <article className="track-card" key={track.title}>
              <div className="track-meta"><span>{track.domain}</span><span>TRACK 0{index + 1}</span></div>
              <div className="track-art" aria-hidden="true"><span>{index ? 'AI' : 'SQL'}</span><i /><i /><i /><i /></div>
              <h3>{track.title}</h3>
              <p>{track.description}</p>
              <div className="track-details"><span>{track.level} level</span><span>{track.modules} modules</span></div>
              <Link to="/login?tab=register" className="track-link">Register to start <Arrow /></Link>
            </article>
          ))}
        </div>
        <p className="static-note">Track previews are available immediately. Sign in to see your personal enrollments and progress.</p>
      </section>

      <section className="content-section monitoring-section watch-wallets-root" aria-label="Cohort and learner monitoring">
        <div className="monitoring-copy"><SectionTitle overline="05 / COHORT VISIBILITY" title="See where learners need support." copy="Educators and analysts can review engagement and identify drop-off points across cohorts—without exposing private learner records on the public site." />
          <ul className="check-list"><li>Monitor activity and completion patterns</li><li>Find friction across tracks and modules</li><li>Keep individual records behind role-based access</li></ul>
        </div>
        <div className="cohort-card">
          <div className="cohort-header"><span>COHORT PULSE</span><span>AUTHORIZED VIEW</span></div>
          <div className="cohort-row"><span className="cohort-index">A</span><div><b>Track engagement</b><small>Module activity over time</small></div><div className="cohort-bars"><i /><i /><i /><i /><i /></div></div>
          <div className="cohort-row"><span className="cohort-index">B</span><div><b>Assessment signals</b><small>Quiz participation pattern</small></div><div className="cohort-bars"><i /><i /><i /><i /><i /></div></div>
          <div className="cohort-row"><span className="cohort-index">C</span><div><b>Progress checkpoints</b><small>Track completion points</small></div><div className="cohort-bars"><i /><i /><i /><i /><i /></div></div>
          <div className="cohort-note">Illustrative interface · No learner data shown</div>
        </div>
      </section>

      <section className="content-section telemetry-section understand-wallet-activity-root" aria-label="Quiz telemetry">
        <div className="telemetry-demo">
          <span className="eyebrow">RAW EVENTS → USEFUL SIGNALS</span>
          <div className="telemetry-event"><span>quiz_attempt</span><code>answers · score · duration</code></div>
          <div className="telemetry-event"><span>skill_diagnostic</span><code>topic · accuracy · trend</code></div>
          <div className="telemetry-output"><span>READABLE DIAGNOSTIC</span><b>Spot strengths. Find the next skill to practice.</b></div>
        </div>
        <div className="telemetry-copy"><SectionTitle overline="06 / HUMAN-READABLE TELEMETRY" title="Make every assessment useful." copy="Quiz attempts, scores, and time-on-task become clear skill diagnostics—helping learners understand what to revisit and teams see where curriculum can improve." />
          <Link className="text-link" to="/login?tab=register">Explore Cognis <Arrow /></Link>
        </div>
      </section>

      <section className="content-section access-section wallet-security-root" aria-label="Authentication and access control">
        <SectionTitle overline="07 / ACCESS BY DESIGN" title="The right access for every role." copy="Authentication and authorization work together to keep each Cognis experience focused and protected." />
        <div className="access-grid">
          <article><span>01</span><h3>Verify by email</h3><p>Brevo delivers one-time codes for account verification and access flows.</p></article>
          <article><span>02</span><h3>Choose how to sign in</h3><p>Use a password or request a one-time login code. Resends use a cooldown.</p></article>
          <article><span>03</span><h3>Role checks at every route</h3><p>Student and Analyst / Admin access is separated before protected tools load.</p></article>
        </div>
      </section>

      <section className="content-section onboarding-section onboarding-and-wallet-root" aria-label="Guided onboarding">
        <SectionTitle overline="08 / GET STARTED" title="From verified account to first lesson." />
        <div className="onboarding-flow">
          <span><b>1</b>Create your account</span><i aria-hidden="true" />
          <span><b>2</b>Confirm your email</span><i aria-hidden="true" />
          <span><b>3</b>Enter the learner portal</span>
        </div>
        <div className="onboarding-cta"><p>Your learning space is ready when you are.</p><Link className="button button-primary" to="/login?tab=register">Create account <Arrow /></Link></div>
      </section>

      <section className="content-section portals-section latest-from-family-root" aria-label="Cognis portals">
        <SectionTitle overline="09 / TWO CONNECTED EXPERIENCES" title="One platform, built around your role." />
        <div className="portal-grid">
          <article className="portal-card"><span className="portal-number">01 / LEARNER</span><h3>Learner Portal</h3><p>Courses, modules, assessments, and your own learning progress—all in one place.</p><Link className="text-link" to="/login?tab=register">Start learning <Arrow /></Link></article>
          <article className="portal-card portal-card-dark"><span className="portal-number">02 / ANALYST &amp; ADMIN</span><h3>Analyst &amp; Admin Console</h3><p>Review cohort analytics, track CRM progression, and turn learning signals into action.</p><Link className="text-link" to="/login">Sign in to your console <Arrow /></Link></article>
        </div>
      </section>

      <section id="analytics" className="content-section analytics-section details-and-real-time-root" aria-label="Analytics and CRM">
        <div><SectionTitle overline="10 / ANALYTICS & CRM" title="Signals in. Clear decisions out." copy="Follow the path from quiz telemetry to lifecycle progression and BI dashboards. Teams see patterns they can act on, while learners keep their own space." /></div>
        <AnalyticsMock />
      </section>

      <section className="content-section privacy-section protect-your-assets-root" aria-label="Data privacy and reliability">
        <div className="privacy-lock" aria-hidden="true">C</div>
        <div><SectionTitle overline="11 / DATA PRIVACY & RELIABILITY" title="Private by default. Clear by design." copy="Cognis persists platform data in PostgreSQL and separates API access by role. Learner-level metrics are not exposed on public pages." /><Link className="text-link" to="/privacy">Read our privacy notice <Arrow /></Link></div>
      </section>

      <section className="content-section pipeline-section organise-your-wallet-root" aria-label="Structured progression">
        <SectionTitle overline="12 / STRUCTURED PROGRESSION" title="Keep tracks and stages in sync." copy="Bring modules, quizzes, cohorts, and CRM lifecycle stages into a shared operating model." />
        <div className="stage-flow"><span>LEARNING TRACKS</span><i>01</i><b>→</b><span>QUIZ SIGNALS</span><i>02</i><b>→</b><span>CRM STAGES</span><i>03</i><b>→</b><span>BI REPORTING</span></div>
      </section>

      <section className="content-section visibility-section see-everything-clearly-root" aria-label="Unified visibility">
        <SectionTitle overline="13 / ONE SHARED VIEW" title="Clarity for learners. Context for teams." copy="A connected view of the learning lifecycle—without mixing personal progress with administrative reporting." />
        <div className="visibility-columns"><div><span>FOR LEARNERS</span><h3>Know what’s next.</h3><p>See your courses, progress, and assessment feedback.</p></div><div><span>FOR TEAMS</span><h3>Understand the pattern.</h3><p>Review cohort signals and lifecycle stages through authorized portals.</p></div></div>
      </section>

      <section className="content-section audience-section friends-of-family-root" aria-label="Who Cognis is built for">
        <SectionTitle overline="14 / MADE FOR THE WORK" title="For people building real capability." />
        <div className="audience-grid">
          <article><span>01</span><h3>Learners</h3><p>Build skills through structured tracks and feedback from assessments.</p></article>
          <article><span>02</span><h3>Educators &amp; IT clubs</h3><p>Organize learning cohorts and understand where learners need support.</p></article>
          <article><span>03</span><h3>Data &amp; business analysts</h3><p>Connect learning signals to lifecycle reporting and clear BI workflows.</p></article>
        </div>
      </section>

      <section id="faq" className="content-section faq-section frequently-asked-questions-root" aria-label="Frequently asked questions">
        <div className="faq-heading"><SectionTitle overline="15 / QUESTIONS, ANSWERED" title="Good to know." copy="The essentials on access, email, roles, and learner data." /><a className="text-link" href="mailto:cognislms@duck.com">Still have questions? <Arrow /></a></div>
        <div className="faq-list">
          {questions.map(({ q, a }, index) => (
            <article className="faq-item" key={q}>
              <h3><button type="button" aria-expanded={openQuestion === index} aria-controls={`faq-answer-${index}`} onClick={() => setOpenQuestion(openQuestion === index ? -1 : index)}>{q}<span aria-hidden="true">{openQuestion === index ? '−' : '+'}</span></button></h3>
              {openQuestion === index && <div id={`faq-answer-${index}`} className="faq-answer"><p>{a}</p></div>}
            </article>
          ))}
        </div>
      </section>

      <section className="closing-cta explore-family-download-call-root" aria-label="Get started with Cognis">
        <span className="eyebrow">A BETTER WAY TO MOVE FORWARD</span>
        <h2>Make learning progress visible.</h2>
        <p>Start a track, measure what matters, and keep the next step clear.</p>
        <div className="hero-actions">
          <Link className="button button-light" to={user ? primaryPath : '/login?tab=register'}>{user ? 'Open dashboard' : 'Register'} <Arrow /></Link>
          {!user && <Link className="button button-outline-light" to="/login">Log in</Link>}
        </div>
      </section>
    </main>
  );
}

export default HomePage;
