import { Link } from 'react-router-dom';
import { FadeInText, RevealCard, RiseHeading } from '../components/MotionPrimitives';

export default function LegalPage({ type }) {
  const privacy = type === 'privacy';
  return (
    <main id="main-content" className="legal-page">
      <span className="eyebrow">COGNIS · {privacy ? 'PRIVACY' : 'TERMS'}</span>
      <RiseHeading as="h1" immediate>{privacy ? 'Privacy notice' : 'Terms of use'}</RiseHeading>
      <FadeInText className="legal-updated">Last updated: December 28, 2026</FadeInText>
      {privacy ? (
        <>
          <FadeInText>This notice explains the information Cognis uses to provide learning, assessment, authentication, and analytics features.</FadeInText>
          <RiseHeading as="h2">Information we process</RiseHeading>
          <FadeInText>Account details such as your name, email address, assigned role, and cohort are used to create and secure your account. Course enrollment, module progress, quiz answers, scores, and assessment activity are stored to operate learning features and provide authorized progress reporting.</FadeInText>
          <RiseHeading as="h2">Email verification and transactional messages</RiseHeading>
          <FadeInText>Cognis uses Brevo to deliver transactional one-time passcodes for account verification, sign-in, and password reset. Your email address and message delivery information are processed to send these messages. Cognis does not use OTP emails as marketing messages.</FadeInText>
          <RiseHeading as="h2">Storage and access</RiseHeading>
          <FadeInText>Platform records are persisted in PostgreSQL. Role-based access controls separate learner features from Analyst and Admin tools. Private learner records and metrics are not made public. Authorized staff may access the data needed to administer learning and reporting workflows.</FadeInText>
          <RiseHeading as="h2">Browser storage and sessions</RiseHeading>
          <FadeInText>Cognis stores your display theme preference in browser localStorage under <code>cognis_theme</code>. Authentication uses a server-managed session and browser session handling; do not share access to a signed-in device.</FadeInText>
          <RiseHeading as="h2">Your choices and contact</RiseHeading>
          <FadeInText>For access, correction, deletion, or other privacy questions, contact <a href="mailto:cognislms@duck.com">cognislms@duck.com</a>. We may need to verify your identity before acting on an account request.</FadeInText>
        </>
      ) : (
        <>
          <FadeInText>By accessing Cognis, you agree to use the platform lawfully and follow these terms. Cognis provides learning tracks, assessment, account authentication, and role-based analytics features.</FadeInText>
          <RiseHeading as="h2">Your account</RiseHeading>
          <FadeInText>Provide accurate account information, verify your email when requested, and keep your sign-in details secure. Your assigned role determines which portals you may use.</FadeInText>
          <RiseHeading as="h2">Acceptable use</RiseHeading>
          <FadeInText>Do not attempt to access another learner’s account or data, disrupt the service, bypass access controls, or submit content you are not authorized to use. Learning and quiz activity may be stored to provide platform features and authorized reporting.</FadeInText>
          <RiseHeading as="h2">Service and changes</RiseHeading>
          <FadeInText>Features may evolve as Cognis is maintained. We may restrict access when needed to protect accounts, data, or service availability. No platform can guarantee uninterrupted availability.</FadeInText>
          <RiseHeading as="h2">Contact</RiseHeading>
          <FadeInText>Questions about these terms can be sent to <a href="mailto:cognislms@duck.com">cognislms@duck.com</a>.</FadeInText>
        </>
      )}
      <RevealCard as="p" className="legal-back"><Link to="/">← Back to Cognis</Link></RevealCard>
    </main>
  );
}
