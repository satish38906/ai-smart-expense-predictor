import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { api, tokenStore } from './api';

const AuthContext = createContext(null);
export const useAuth = () => useContext(AuthContext);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [booting, setBooting] = useState(Boolean(tokenStore.get()));
  const [authNotice, setAuthNotice] = useState('');

  const logout = useCallback(() => {
    tokenStore.clear();
    setUser(null);
  }, []);

  // restore session on first load
  useEffect(() => {
    if (!tokenStore.get()) return;
    api
      .get('/profile')
      .then(setUser)
      .catch(() => tokenStore.clear())
      .finally(() => setBooting(false));
  }, []);

  // any 401 from the API logs the user out
  useEffect(() => {
    window.addEventListener('auth:logout', logout);
    return () => window.removeEventListener('auth:logout', logout);
  }, [logout]);

  const handleAuth = ({ token, user: u }) => {
    tokenStore.set(token);
    setUser(u);
  };

  const register = async (form) => {
    handleAuth(await api.post('/auth/register', form));
    setAuthNotice('Your FinSmart account has been created successfully.');
  };

  const value = {
    user,
    booting,
    authNotice,
    logout,
    setUser,
    clearAuthNotice: () => setAuthNotice(''),
    login: async (email, password) => handleAuth(await api.post('/auth/login', { email, password })),
    register,
  };
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
