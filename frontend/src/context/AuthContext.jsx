import { createContext, useContext, useEffect, useState } from 'react';
import api from '../api/client';

const AuthContext = createContext(null);

const normalizeRole = (role) => {
  const normalized = role?.trim().toLowerCase();
  return normalized === 'learner' ? 'student' : normalized;
};

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  const applySession = (data) => {
    const profile = { user_id: data.user_id, full_name: data.full_name, role: normalizeRole(data.role) };
    setUser(profile);
    return profile;
  };

  useEffect(() => {
    api.get('/auth/me')
      .then(({ data }) => setUser((current) => current || { ...data, role: normalizeRole(data.role) }))
      .catch(() => {})
      .finally(() => setLoading(false));
  }, []);

  const login = async (email, password) => {
    const { data } = await api.post('/auth/login', { email, password });
    return applySession(data.user);
  };

  const loginWithOtp = async (email, otp_code) => {
    const { data } = await api.post('/auth/login-otp', { email, otp_code });
    return applySession(data.user);
  };

  const verifyEmailOtp = async (email, otp_code) => {
    const { data } = await api.post('/auth/verify-email', { email, otp_code });
    return applySession(data.user);
  };

  const resetPassword = async (email, otp_code, new_password) => {
    const { data } = await api.post('/auth/reset-password', { email, otp_code, new_password });
    return applySession(data.user);
  };

  const logout = async () => {
    try {
      await api.post('/auth/logout');
    } finally {
      setUser(null);
    }
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, loginWithOtp, verifyEmailOtp, resetPassword, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export const useAuth = () => useContext(AuthContext);
