/** Role picker for the Prism mock only (Prism always returns the same example user). Never shown in a production build. */
export const MOCK_ROLE_PICKER = import.meta.env.DEV && import.meta.env.VITE_MOCK_ROLE_PICKER === 'true';

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export type FieldErrors = { email?: string; password?: string };

/** Client-side checks that mirror LoginRequest in docs/openapi.yaml (email format, password ≥ 8). */
export function validateLogin(email: string, password: string): FieldErrors {
  const errors: FieldErrors = {};
  if (!email.trim()) errors.email = 'Enter your email address.';
  else if (!EMAIL_PATTERN.test(email.trim())) errors.email = 'Enter a valid email address.';
  if (!password) errors.password = 'Enter your password.';
  else if (password.length < 8) errors.password = 'The password has at least 8 characters.';
  return errors;
}
