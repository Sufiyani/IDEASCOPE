// Who is logged in, for the whole app: useAuth() → { user, ready, signIn, signOut, ... }.
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { changePassword, getMe, login, logout } from '../api/auth';
import { tokens } from '../api/client';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [ready, setReady] = useState(false); // false until the saved session was checked
  // the temporary password just typed at login, kept in memory only (never stored), so the
  // forced change-password page does not ask for it again (and the browser cannot fill in
  // a different saved password there)
  const [tempPassword, setTempPassword] = useState('');

  useEffect(() => {
    if (!tokens.access()) {
      setReady(true);
      return;
    }
    getMe()
      .then(setUser)
      .catch(() => tokens.clear())
      .finally(() => setReady(true));
  }, []);

  useEffect(() => {
    const loggedOut = () => setUser(null);
    const mustChange = () => setUser((u) => (u ? { ...u, must_change_password: true } : u));
    window.addEventListener('auth:logout', loggedOut);
    window.addEventListener('auth:password-change', mustChange);
    return () => {
      window.removeEventListener('auth:logout', loggedOut);
      window.removeEventListener('auth:password-change', mustChange);
    };
  }, []);

  const signIn = useCallback(async (username, password) => {
    const result = await login(username, password);
    setTempPassword(result.user.must_change_password ? password : '');
    setUser(result.user);
    return result.user;
  }, []);

  const updatePassword = useCallback(async (current, next) => {
    const result = await changePassword(current, next);
    setTempPassword('');
    setUser(result.user);
    return result.user;
  }, []);

  const signOut = useCallback(async () => {
    try {
      await logout();
    } finally {
      setTempPassword('');
      setUser(null);
    }
  }, []);

  const value = useMemo(
    () => ({
      user,
      ready,
      isAdmin: user?.role === 'admin',
      signIn,
      signOut,
      updatePassword,
      tempPassword,
    }),
    [user, ready, signIn, signOut, updatePassword, tempPassword],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const value = useContext(AuthContext);
  if (!value) throw new Error('useAuth must be used inside <AuthProvider>');
  return value;
}
