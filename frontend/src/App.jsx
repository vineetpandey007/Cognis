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
          <div className="footer-bottom">
            <span>© {new Date().getFullYear()} Cognis</span>
            <div className="footer-credit">
              <span>Engineered by Vineet Pandey</span>
              <a href="https://github.com/vineetpandey007" target="_blank" rel="noopener noreferrer" aria-label="Vineet Pandey on GitHub">
                <svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M12 .5C5.65.5.5 5.75.5 12.25c0 5.19 3.36 9.59 8.03 11.14.59.11.81-.26.81-.57v-2.02c-3.27.72-3.96-1.42-3.96-1.42-.54-1.39-1.31-1.76-1.31-1.76-1.07-.75.08-.74.08-.74 1.18.08 1.8 1.23 1.8 1.23 1.05 1.83 2.75 1.3 3.42.99.11-.77.41-1.3.74-1.6-2.61-.3-5.35-1.34-5.35-5.97 0-1.32.47-2.4 1.23-3.25-.12-.3-.54-1.54.12-3.2 0 0 1-.32 3.3 1.24a11.5 11.5 0 0 1 6 0c2.29-1.56 3.29-1.24 3.29-1.24.66 1.66.24 2.9.12 3.2.77.85 1.23 1.93 1.23 3.25 0 4.64-2.74 5.66-5.36 5.96.42.37.79 1.1.79 2.22v3.29c0 .31.22.69.82.57A11.76 11.76 0 0 0 23.5 12.25C23.5 5.75 18.35.5 12 .5Z" /></svg>
              </a>
              <a href="https://www.linkedin.com/in/vineetpandey007" target="_blank" rel="noopener noreferrer" aria-label="Vineet Pandey on LinkedIn">
                <svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><path d="M16 8a6 6 0 0 1 6 6v7h-4v-7a2 2 0 0 0-4 0v7h-4v-7a6 6 0 0 1 6-6ZM2 9h4v12H2zM4 3a2 2 0 1 0 0 4 2 2 0 0 0 0-4Z" /></svg>
              </a>
            </div>
          </div>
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
