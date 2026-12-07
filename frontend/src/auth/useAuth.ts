import { createContext, useContext } from 'react';
import type { Role, User } from '../api/client';

export type Message = { title: string; detail: string };
export type SignInError = Message & { fieldErrors?: Record<string, string> };

export type AuthState = {
  user: User | null;
  /** Why the user was signed out (shown once on the login page), e.g. an expired session. */
  notice: Message | null;
  /**
   * Signs in with POST /auth/login. Returns an error to show, or null on success.
   * `mockRole` is only used with the Prism mock, which always answers with the same example user.
   */
  signIn: (email: string, password: string, mockRole?: Role) => Promise<SignInError | null>;
  signOut: (notice?: Message) => void;
};

export const AuthContext = createContext<AuthState | undefined>(undefined);

export const SESSION_EXPIRED: Message = {
  title: 'Your session has expired',
  detail: 'Please sign in again.',
};

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside <AuthProvider>');
  return ctx;
}
