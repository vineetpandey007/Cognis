import { createContext, useContext, useLayoutEffect, useMemo, useState } from 'react';

const ThemeContext = createContext(null);
const STORAGE_KEY = 'cognis_theme';

function getInitialTheme() {
  try {
    const stored = window.localStorage.getItem(STORAGE_KEY);
    if (stored === 'light' || stored === 'dark') return stored;
  } catch {
    // Theme persistence is optional when storage is unavailable.
  }
  return 'light';
}

export function ThemeProvider({ children }) {
  const [theme, setTheme] = useState(getInitialTheme);

  useLayoutEffect(() => {
    document.documentElement.dataset.theme = theme;
    document.documentElement.classList.toggle('dark', theme === 'dark');
    try {
      window.localStorage.setItem(STORAGE_KEY, theme);
    } catch {
      // Keep the in-memory preference even when storage is unavailable.
    }
  }, [theme]);

  const toggleTheme = ({ x = window.innerWidth / 2, y = 0 } = {}) => {
    const nextTheme = theme === 'dark' ? 'light' : 'dark';
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    const startViewTransition = document.startViewTransition?.bind(document);

    if (!startViewTransition || reducedMotion) {
      setTheme(nextTheme);
      return;
    }

    document.documentElement.style.setProperty('--theme-wipe-x', `${x}px`);
    document.documentElement.style.setProperty('--theme-wipe-y', `${y}px`);
    const transition = startViewTransition(() => {
      document.documentElement.dataset.theme = nextTheme;
      document.documentElement.classList.toggle('dark', nextTheme === 'dark');
      setTheme(nextTheme);
    });
    transition.finished.finally(() => {
      document.documentElement.style.removeProperty('--theme-wipe-x');
      document.documentElement.style.removeProperty('--theme-wipe-y');
    }).catch(() => {});
  };

  const value = useMemo(() => ({
    theme,
    toggleTheme,
  }), [theme]);

  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}

export const useTheme = () => useContext(ThemeContext);
