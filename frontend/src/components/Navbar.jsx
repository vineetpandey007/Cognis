import { useEffect, useRef, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { useTheme } from '../context/ThemeContext';

const sections = [
  ['Overview', 'overview'],
  ['Tracks', 'tracks'],
  ['How it works', 'how-it-works'],
  ['Analytics', 'analytics'],
  ['FAQ', 'faq'],
];

export default function Navbar() {
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const location = useLocation();
  const activeTab = new URLSearchParams(location.search).get('tab');
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [accountOpen, setAccountOpen] = useState(false);
  const menuButtonRef = useRef(null);
  const drawerRef = useRef(null);

  useEffect(() => {
    if (!drawerOpen) return undefined;
    const onKeyDown = (event) => {
      if (event.key === 'Escape') {
        setDrawerOpen(false);
        menuButtonRef.current?.focus();
      }
    };
    document.addEventListener('keydown', onKeyDown);
    drawerRef.current?.querySelector('a, button')?.focus();
    return () => document.removeEventListener('keydown', onKeyDown);
  }, [drawerOpen]);

  useEffect(() => {
    setDrawerOpen(false);
    setAccountOpen(false);
  }, [location.pathname, location.hash]);

  const closeDrawer = () => {
    setDrawerOpen(false);
    menuButtonRef.current?.focus();
  };
  const handleSignOut = async () => {
    await logout();
    setAccountOpen(false);
  };
  const sectionLinks = (className = '') => sections.map(([label, id]) => (
    <a key={id} href={`/#${id}`} className={className} aria-current={location.pathname === '/' && location.hash === `#${id}` ? 'page' : undefined}>
      {label}
    </a>
  ));

  return (
    <>
      <a className="skip-link" href="#main-content">Skip to main content</a>
      <header className="site-header">
        <nav className="site-nav" aria-label="Main navigation">
          <Link to="/" className="wordmark" aria-label="Cognis home">Cognis<span aria-hidden="true">.</span></Link>
          <div className="nav-links">{sectionLinks()}</div>
          <div className="nav-actions">
            <button type="button" className="icon-button theme-toggle" onClick={toggleTheme} aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} theme`}>
              {theme === 'dark' ? '☼' : '◐'}
            </button>
            {user ? (
              <>
                <Link className="button button-small button-secondary" to={user.role === 'analyst_admin' ? '/analytics' : '/learn'}>
                  {user.role === 'analyst_admin' ? 'Open dashboard' : 'Go to learning'}
                </Link>
                {user.role === 'analyst_admin' && <Link className="nav-optional" to="/crm" aria-current={location.pathname === '/crm' ? 'page' : undefined}>CRM</Link>}
                {user.role === 'analyst_admin' && <Link className="nav-optional" to="/learn" aria-current={location.pathname === '/learn' ? 'page' : undefined}>Learning</Link>}
                <details className="account-menu" open={accountOpen} onToggle={(event) => setAccountOpen(event.currentTarget.open)}>
                  <summary aria-label="Account menu">{user.full_name?.split(' ')[0] || 'Account'}</summary>
                  <div className="account-popover">
                    <span className="muted">{user.role === 'analyst_admin' ? 'Analyst / Admin' : 'Student'}</span>
                    <button type="button" onClick={handleSignOut}>Sign out</button>
                  </div>
                </details>
              </>
            ) : (
              <>
                <Link className="nav-login" to="/login" aria-current={location.pathname === '/login' && activeTab !== 'register' ? 'page' : undefined}>Log in</Link>
                <Link className="button button-small button-primary nav-register" to="/login?tab=register" aria-current={location.pathname === '/login' && activeTab === 'register' ? 'page' : undefined}>Register</Link>
              </>
            )}
          </div>
          <button
            ref={menuButtonRef}
            type="button"
            className="mobile-menu-button"
            aria-label={drawerOpen ? 'Close navigation menu' : 'Open navigation menu'}
            aria-expanded={drawerOpen}
            aria-controls="mobile-navigation"
            onClick={() => setDrawerOpen((open) => !open)}
          >
            <span aria-hidden="true">{drawerOpen ? '×' : '☰'}</span>
          </button>
        </nav>
        {drawerOpen && (
          <div id="mobile-navigation" ref={drawerRef} className="mobile-drawer">
            {sectionLinks('drawer-link')}
            {user ? (
              <>
                <Link className="drawer-link" to={user.role === 'analyst_admin' ? '/analytics' : '/learn'}>{user.role === 'analyst_admin' ? 'Open dashboard' : 'Go to learning'}</Link>
                {user.role === 'analyst_admin' && <Link className="drawer-link" to="/crm">CRM</Link>}
                {user.role === 'analyst_admin' && <Link className="drawer-link" to="/learn">Learning</Link>}
                <button className="drawer-link" type="button" onClick={handleSignOut}>Sign out</button>
              </>
            ) : (
              <>
                <Link className="drawer-link" to="/login">Log in</Link>
                <Link className="button button-primary" to="/login?tab=register">Register</Link>
              </>
            )}
            <button className="drawer-link" type="button" onClick={toggleTheme}>Switch to {theme === 'dark' ? 'light' : 'dark'} theme</button>
          </div>
        )}
      </header>
    </>
  );
}
