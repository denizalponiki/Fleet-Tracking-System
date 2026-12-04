import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from 'react';
import { api, setAccessToken, type User } from '../api/client';
import { problemMessage } from '../api/problem';

type AuthState = {
  user: User | null;
  /** Signs in with POST /auth/login. Returns an error message to show, or null on success. */
  signIn: (email: string, password: string) => Promise<{ title: string; detail: string } | null>;
  signOut: () => void;
};

const AuthContext = createContext<AuthState | undefined>(undefined);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);

  const signIn = useCallback<AuthState['signIn']>(async (email, password) => {
    try {
      const { data, error } = await api.POST('/auth/login', { body: { email, password } });
      if (error || !data) {
        return problemMessage(error, 'The email or password is incorrect.');
      }
      setAccessToken(data.accessToken);
      setUser(data.user);
      return null;
    } catch {
      return { title: 'Server not reachable', detail: 'Check your connection and try again.' };
    }
  }, []);

  const signOut = useCallback(() => {
    setAccessToken(null);
    setUser(null);
  }, []);

  const value = useMemo(() => ({ user, signIn, signOut }), [user, signIn, signOut]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside <AuthProvider>');
  return ctx;
}
