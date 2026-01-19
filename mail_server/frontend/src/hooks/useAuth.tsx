import { createContext, useContext, useEffect, useState, type ReactNode } from 'react';
import type { User } from '../types';
import { login as apiLogin, register as apiRegister } from '../lib/api';

interface AuthContextType {
  user: User | null;
  token: string | null;
  login: (email: string, password: string, mfaCode?: string) => Promise<void>;
  register: (email: string, password: string) => Promise<void>;
  logout: () => void;
  completeLogin: (email: string, token: string) => void;
}

const AuthContext = createContext<AuthContextType | null>(null);
const TOKEN_KEY = 'authToken';
const EMAIL_KEY = 'authEmail';

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(null);

  useEffect(() => {
    const storedToken = localStorage.getItem(TOKEN_KEY);
    const storedEmail = localStorage.getItem(EMAIL_KEY);
    if (storedToken && storedEmail) {
      setToken(storedToken);
      setUser({ id: 'current', email: storedEmail });
    }
  }, []);

  const completeLogin = (email: string, authToken: string) => {
    localStorage.setItem(TOKEN_KEY, authToken);
    localStorage.setItem(EMAIL_KEY, email);
    setToken(authToken);
    setUser({ id: 'current', email });
  };

  const login = async (email: string, password: string, mfaCode?: string) => {
    const response = await apiLogin(email, password, mfaCode);
    completeLogin(email, response.token);
  };

  const register = async (email: string, password: string) => {
    await apiRegister(email, password);
  };

  const logout = () => {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(EMAIL_KEY);
    setToken(null);
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, token, login, register, logout, completeLogin }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error('useAuth must be used within AuthProvider');
  return context;
}
