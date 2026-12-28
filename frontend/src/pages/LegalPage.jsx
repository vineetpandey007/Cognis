import { Link } from 'react-router-dom';

export default function LegalPage({ type }) {
  const privacy = type === 'privacy';
  return (
    <main id="main-content" className="legal-page">
      <span className="eyebrow">COGNIS · {privacy ? 'PRIVACY' : 'TERMS'}</span>
      <h1>{privacy ? 'Privacy notice' : 'Terms of use'}</h1>
      <p className="legal-updated">Last updated: December 28, 2026</p>
      {privacy ? (
        <>
          <p>This notice explains the information Cognis uses to provide learning, assessment, authentication, and analytics features.</p>
          <h2>Information we process</h2>
          <p>Account details such as your name, email address, assigned role, and cohort are used to create and secure your account. Course enrollment, module progress, quiz answers, scores, and assessment activity are stored to operate learning features and provide authorized progress reporting.</p>
          <h2>Email verification and transactional messages</h2>
          <p>Cognis uses Brevo to deliver transactional one-time passcodes for account verification, sign-in, and password reset. Your email address and message delivery information are processed to send these messages. Cognis does not use OTP emails as marketing messages.</p>
          <h2>Storage and access</h2>
          <p>Platform records are persisted in PostgreSQL. Role-based access controls separate learner features from Analyst and Admin tools. Private learner records and metrics are not made public. Authorized staff may access the data needed to administer learning and reporting workflows.</p>
          <h2>Browser storage and sessions</h2>
          <p>Cognis stores your display theme preference in browser localStorage under <code>cognis_theme</code>. Authentication uses a server-managed session and browser session handling; do not share access to a signed-in device.</p>
          <h2>Your choices and contact</h2>
          <p>For access, correction, deletion, or other privacy questions, contact <a href="mailto:cognislms@duck.com">cognislms@duck.com</a>. We may need to verify your identity before acting on an account request.</p>
        </>
      ) : (
        <>
          <p>By accessing Cognis, you agree to use the platform lawfully and follow these terms. Cognis provides learning tracks, assessment, account authentication, and role-based analytics features.</p>
          <h2>Your account</h2>
          <p>Provide accurate account information, verify your email when requested, and keep your sign-in details secure. Your assigned role determines which portals you may use.</p>
          <h2>Acceptable use</h2>
          <p>Do not attempt to access another learner’s account or data, disrupt the service, bypass access controls, or submit content you are not authorized to use. Learning and quiz activity may be stored to provide platform features and authorized reporting.</p>
          <h2>Service and changes</h2>
          <p>Features may evolve as Cognis is maintained. We may restrict access when needed to protect accounts, data, or service availability. No platform can guarantee uninterrupted availability.</p>
          <h2>Contact</h2>
          <p>Questions about these terms can be sent to <a href="mailto:cognislms@duck.com">cognislms@duck.com</a>.</p>
        </>
      )}
      <p className="legal-back"><Link to="/">← Back to Cognis</Link></p>
    </main>
  );
}
