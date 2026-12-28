import { useEffect, useRef, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { ChevronDown, Menu, Moon, Sun, X } from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { useTheme } from '../context/ThemeContext';
import { AnimatePresence, motion } from './MotionPrimitives';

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
  const accountButtonRef = useRef(null);
  const drawerRef = useRef(null);

  useEffect(() => {
    if (!drawerOpen && !accountOpen) return undefined;
    const onKeyDown = (event) => {
      if (event.key === 'Escape') {
        if (drawerOpen) {
          setDrawerOpen(false);
          menuButtonRef.current?.focus();
        }
        if (accountOpen) {
          setAccountOpen(false);
          accountButtonRef.current?.focus();
        }
      }
    };
    document.addEventListener('keydown', onKeyDown);
    if (drawerOpen) drawerRef.current?.querySelector('a, button')?.focus();
    return () => document.removeEventListener('keydown', onKeyDown);
  }, [accountOpen, drawerOpen]);

  useEffect(() => {
    setDrawerOpen(false);
    setAccountOpen(false);
  }, [location.pathname, location.hash]);

  const closeDrawer = () => {
    setDrawerOpen(false);
    menuButtonRef.current?.focus();
  };
  const handleSignOut = async () => {
    try {
      await logout();
    } finally {
      setAccountOpen(false);
      if (drawerOpen) closeDrawer();
      else setDrawerOpen(false);
    }
  };
  const handleSectionLinkClick = (event, id) => {
    if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    setDrawerOpen(false);
    if (location.pathname === '/' && location.hash === `#${id}`) {
      event.preventDefault();
      const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      document.getElementById(id)?.scrollIntoView({ behavior: reducedMotion ? 'auto' : 'smooth' });
    }
  };
  const sectionLinks = (className = '') => sections.map(([label, id]) => (
    <Link
      key={id}
      to={`/#${id}`}
      className={className}
      aria-current={location.pathname === '/' && location.hash === `#${id}` ? 'page' : undefined}
      onClick={(event) => handleSectionLinkClick(event, id)}
    >
      {label}
    </Link>
  ));

  return (
    <>
      <a className="skip-link" href="#main-content">Skip to main content</a>
      <header className="site-header">
        <nav className="site-nav" aria-label="Main navigation">
          <Link to="/" className="wordmark" aria-label="Cognis home">Cognis<span aria-hidden="true">.</span></Link>
          <div className="nav-links">{sectionLinks()}</div>
          <div className="nav-actions">
            <button type="button" className="icon-button theme-toggle" onClick={(event) => toggleTheme({ x: event.clientX, y: event.clientY })} aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} theme`}>
              {theme === 'dark' ? <Sun size={17} aria-hidden="true" /> : <Moon size={16} aria-hidden="true" />}
            </button>
            {user ? (
              <>
                <Link className="button button-small button-secondary" to={user.role === 'analyst_admin' ? '/analytics' : '/learn'}>
                  {user.role === 'analyst_admin' ? 'Open dashboard' : 'Go to learning'}
                </Link>
                {user.role === 'analyst_admin' && <Link className="nav-optional" to="/crm" aria-current={location.pathname === '/crm' ? 'page' : undefined}>CRM</Link>}
                <div className="account-menu">
                  <button
                    ref={accountButtonRef}
                    type="button"
                    className="account-menu-trigger"
                    aria-label="Account menu"
                    aria-expanded={accountOpen}
                    onClick={() => setAccountOpen((open) => !open)}
                  >
                    {user.full_name?.split(' ')[0] || 'Account'} <ChevronDown size={14} aria-hidden="true" />
                  </button>
                  <AnimatePresence>
                    {accountOpen && (
                      <motion.div
                        className="account-popover"
                        initial={{ opacity: 0, y: -6, scale: 0.98 }}
                        animate={{ opacity: 1, y: 0, scale: 1 }}
                        exit={{ opacity: 0, y: -6, scale: 0.98 }}
                        transition={{ duration: 0.18 }}
                      >
                        <span className="muted">{user.role === 'analyst_admin' ? 'Analyst / Admin' : 'Student'}</span>
                        <button type="button" onClick={handleSignOut}>Sign out</button>
                      </motion.div>
                    )}
                  </AnimatePresence>
                </div>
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
            onClick={() => drawerOpen ? closeDrawer() : setDrawerOpen(true)}
          >
            {drawerOpen ? <X size={20} aria-hidden="true" /> : <Menu size={20} aria-hidden="true" />}
          </button>
        </nav>
        <AnimatePresence>
        {drawerOpen && (
          <motion.div
            id="mobile-navigation"
            ref={drawerRef}
            className="mobile-drawer mobile-drawer-motion"
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: 'auto' }}
            exit={{ opacity: 0, height: 0 }}
            transition={{ duration: 0.24, ease: [0.16, 1, 0.3, 1] }}
          >
            {sectionLinks('drawer-link')}
            {user ? (
              <>
                <Link className="drawer-link" to={user.role === 'analyst_admin' ? '/analytics' : '/learn'}>{user.role === 'analyst_admin' ? 'Open dashboard' : 'Go to learning'}</Link>
                {user.role === 'analyst_admin' && <Link className="drawer-link" to="/crm">CRM</Link>}
                <button className="drawer-link" type="button" onClick={handleSignOut}>Sign out</button>
              </>
            ) : (
              <>
                <Link className="drawer-link" to="/login">Log in</Link>
                <Link className="button button-primary" to="/login?tab=register">Register</Link>
              </>
            )}
            <button className="drawer-link" type="button" onClick={(event) => toggleTheme({ x: event.clientX, y: event.clientY })}>
              {theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'}
            </button>
          </motion.div>
        )}
        </AnimatePresence>
      </header>
    </>
  );
}
