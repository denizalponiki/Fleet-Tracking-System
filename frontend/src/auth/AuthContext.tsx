import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import { api, setAccessToken, setUnauthorizedHandler, type User } from '../api/client';
import { problemFieldErrors, problemMessage } from '../api/problem';
import { AuthContext, SESSION_EXPIRED, type AuthState, type Message } from './useAuth';

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [notice, setNotice] = useState<Message | null>(null);
  const expiryTimer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);

  const signOut = useCallback((reason?: Message) => {
    clearTimeout(expiryTimer.current);
    setAccessToken(null);
    setUser(null);
    setNotice(reason ?? null);
  }, []);

  useEffect(() => {
    // A 401 on any later call means the token expired or was revoked (US-38 AC2).
    setUnauthorizedHandler(() => signOut(SESSION_EXPIRED));
    return () => {
      setUnauthorizedHandler(null);
      clearTimeout(expiryTimer.current);
    };
  }, [signOut]);

  const signIn = useCallback<AuthState['signIn']>(
    async (email, password, mockRole) => {
      try {
        const { data, error } = await api.POST('/auth/login', { body: { email, password } });
        if (error || !data) {
          return { ...problemMessage(error, 'The email or password is incorrect.'), fieldErrors: problemFieldErrors(error) };
        }
        setAccessToken(data.accessToken);
        setUser(mockRole ? { ...data.user, role: mockRole } : data.user);
        setNotice(null);
        // Sign out when the token runs out (TokenResponse.expiresIn, in seconds), not only on the next failing call.
        clearTimeout(expiryTimer.current);
        expiryTimer.current = setTimeout(() => signOut(SESSION_EXPIRED), data.expiresIn * 1000);
        return null;
      } catch {
        return { title: 'Server not reachable', detail: 'Check your connection and try again.' };
      }
    },
    [signOut],
  );

  const value = useMemo(() => ({ user, notice, signIn, signOut }), [user, notice, signIn, signOut]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
