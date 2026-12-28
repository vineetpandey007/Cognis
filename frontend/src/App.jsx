import { useEffect } from 'react';
import { BrowserRouter, Link, Navigate, Route, Routes, useLocation } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import { ThemeProvider } from './context/ThemeContext';
import ErrorBoundary from './components/ErrorBoundary';
import Navbar from './components/Navbar';
import HomePage from './pages/HomePage';
import LegalPage from './pages/LegalPage';
import LoginPage from './pages/LoginPage';
import StudentPortalPage from './pages/StudentPortalPage';
import AnalystDashboardPage from './pages/AnalystDashboardPage';
import CrmPipelinePage from './pages/CrmPipelinePage';
import { MotionConfig, ScrollProgressBar } from './components/MotionPrimitives';

function rolePath(user) {
  return user?.role === 'analyst_admin' ? '/analytics' : '/learn';
}

function ProtectedRoute({ children, allowedRole }) {
  const { user, loading } = useAuth();
  const location = useLocation();
  if (loading) return <div className="route-loading" role="status">Loading your session…</div>;
  if (!user) return <Navigate to="/login" replace state={{ from: location }} />;
  if (allowedRole && user.role !== allowedRole) return <Navigate to="/unauthorized" replace />;
  return <main id="main-content" className="portal-shell">{children}</main>;
}

function AuthEntryRoute() {
  const { user, loading } = useAuth();
  if (loading) return <div className="route-loading" role="status">Loading your session…</div>;
  if (user) return <Navigate to={rolePath(user)} replace />;
  return <LoginPage />;
}

function UnauthorizedPage() {
  return (
    <main id="main-content" className="message-page">
      <p className="eyebrow">403 · Unauthorized</p>
      <h1>This portal isn’t available to your account.</h1>
      <p>Your Cognis role does not have permission to access this area.</p>
      <Link className="button button-primary" to="/">Return home</Link>
    </main>
  );
}

function NotFoundPage() {
  return (
    <main id="main-content" className="message-page">
      <p className="eyebrow">404 · Not found</p>
      <h1>That page doesn’t exist.</h1>
      <p>Check the address or return to Cognis.</p>
      <Link className="button button-primary" to="/">Go to home</Link>
    </main>
  );
}

function ScrollToHash() {
  const { pathname, hash, key } = useLocation();

  useEffect(() => {
    if (!hash) {
      window.scrollTo({ top: 0, behavior: 'auto' });
      return undefined;
    }

    const frame = window.requestAnimationFrame(() => {
      const target = document.getElementById(hash.slice(1));
      const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      target?.scrollIntoView({ behavior: reducedMotion ? 'auto' : 'smooth' });
    });
    return () => window.cancelAnimationFrame(frame);
  }, [hash, key, pathname]);

  return null;
}

function RouteShell() {
  const { pathname } = useLocation();
  const isPublicRoute = ['/', '/privacy', '/terms'].includes(pathname.replace(/\/+$/, '') || '/');

  return (
    <>
      <ScrollToHash />
      <Navbar />
      <Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/login" element={<AuthEntryRoute />} />
        <Route path="/register" element={<Navigate to="/login?tab=register" replace />} />
        <Route path="/forgot-password" element={<Navigate to="/login?tab=reset" replace />} />
        <Route path="/privacy" element={<LegalPage type="privacy" />} />
        <Route path="/terms" element={<LegalPage type="terms" />} />
        <Route path="/unauthorized" element={<UnauthorizedPage />} />
        <Route path="/learn" element={<ProtectedRoute allowedRole="student"><StudentPortalPage /></ProtectedRoute>} />
        <Route path="/analytics" element={<ProtectedRoute allowedRole="analyst_admin"><AnalystDashboardPage /></ProtectedRoute>} />
        <Route path="/crm" element={<ProtectedRoute allowedRole="analyst_admin"><CrmPipelinePage /></ProtectedRoute>} />
        <Route path="*" element={<NotFoundPage />} />
      </Routes>
      {isPublicRoute && (
        <footer className="site-footer">
          <div className="footer-inner">
            <div><Link to="/" className="wordmark">Cognis<span aria-hidden="true">.</span></Link><p>Learning, assessment, and analytics in one connected platform.</p></div>
            <div className="footer-column"><strong>Platform</strong><Link to="/#overview">Overview</Link><Link to="/#tracks">Learning tracks</Link><Link to="/#analytics">Analytics</Link></div>
            <div className="footer-column"><strong>Access</strong><Link to="/login?tab=password">Log in</Link><Link to="/login?tab=otp">Login OTP</Link><Link to="/login?tab=register">Register</Link><Link to="/login?tab=reset">Forgot password</Link></div>
            <div className="footer-column"><strong>Legal</strong><Link to="/privacy">Privacy</Link><Link to="/terms">Terms</Link></div>
            <div className="footer-column"><strong>Support</strong><a href="mailto:cognislms@duck.com">cognislms@duck.com</a></div>
          </div>
          <div className="footer-bottom"><span>© {new Date().getFullYear()} Cognis</span><span>Built for learning that moves forward.</span></div>
        </footer>
      )}
    </>
  );
}

export default function App() {
  return (
    <MotionConfig reducedMotion="user">
      <ScrollProgressBar />
      <ErrorBoundary>
        <ThemeProvider>
          <AuthProvider>
            <BrowserRouter><RouteShell /></BrowserRouter>
          </AuthProvider>
        </ThemeProvider>
      </ErrorBoundary>
    </MotionConfig>
  );
}
