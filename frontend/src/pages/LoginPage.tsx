import { useRef, useState, type FormEvent } from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import type { Role } from '../api/client';
import { useAuth } from '../auth/useAuth';
import { Banner } from '../components/Banner';
import { Button } from '../components/Button';
import { Icon, type IconName } from '../components/Icon';
import { Input } from '../components/Input';
import { Logo } from '../components/Logo';
import { PasswordInput } from '../components/PasswordInput';
import { canAccess, homePath, ROLE_LABEL } from '../navigation/nav';
import { MOCK_ROLE_PICKER, validateLogin, type FieldErrors } from './login';

const FEATURES: { text: string; icon: IconName }[] = [
  { text: 'Only safe vehicles are recommended', icon: 'shield-check' },
  { text: 'Maintenance alerts from real mileage', icon: 'gauge' },
  { text: 'Share rides to the same destination', icon: 'users' },
];

/** The dashed route of screen S1 (Figma). It fills the space above the headline and leaves the panel on the right. */
function RouteLine() {
  return (
    <svg viewBox="0 220 760 200" preserveAspectRatio="xMaxYMid meet" fill="none" focusable="false" className="-mx-16 my-6 min-h-0 w-[calc(100%+8rem)] flex-1">
      <path d="M218 404C360 404 390 252 495 252C560 252 615 290 675 290C715 290 742 262 761 236" stroke="#FFFFFF" strokeOpacity="0.4" strokeWidth="2.5" strokeDasharray="10 9" strokeLinecap="round" />
      <circle cx="218" cy="404" r="8" fill="#FFFFFF" fillOpacity="0.55" />
      <circle cx="519" cy="253.5" r="5.5" fill="#90E0EF" fillOpacity="0.8" />
    </svg>
  );
}

/** US-38 · Screen S1 (Figma): sign-in for every role. */
export function LoginPage({ mockRolePicker = MOCK_ROLE_PICKER }: { mockRolePicker?: boolean }) {
  const { user, notice, signIn } = useAuth();
  const location = useLocation();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [mockRole, setMockRole] = useState<Role>('STAFF');
  const [fieldErrors, setFieldErrors] = useState<FieldErrors>({});
  const [error, setError] = useState<{ title: string; detail: string } | null>(null);
  const [loading, setLoading] = useState(false);
  const [forgot, setForgot] = useState(false);
  const formRef = useRef<HTMLFormElement>(null);

  /** Moves keyboard focus to the first field with an error, so it is announced and can be fixed at once. */
  function focusFirstInvalid() {
    requestAnimationFrame(() => formRef.current?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus());
  }

  if (user) {
    // Go back to the page that asked for sign-in if the role may open it, otherwise to the role's first page.
    const from = (location.state as { from?: string } | null)?.from;
    return <Navigate to={from && canAccess(user.role, from.split('?')[0]!) ? from : homePath(user.role)} replace />;
  }

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    const errors = validateLogin(email, password);
    setFieldErrors(errors);
    if (errors.email || errors.password) {
      focusFirstInvalid();
      return;
    }

    setLoading(true);
    const result = await signIn(email.trim(), password, mockRolePicker ? mockRole : undefined);
    setLoading(false);
    if (result) {
      // A 400 with field errors (Problem.errors) is shown next to the fields; anything else as a banner.
      const apiFields = { email: result.fieldErrors?.email, password: result.fieldErrors?.password };
      if (apiFields.email || apiFields.password) {
        setFieldErrors(apiFields);
        focusFirstInvalid();
      } else {
        setError(result);
      }
    }
    // On success the component re-renders with `user` set and redirects (see above).
  }

  return (
    <div className="flex min-h-screen bg-page">
      <section
        aria-hidden="true"
        className="relative hidden w-[52%] flex-col overflow-hidden bg-gradient-to-br from-navy via-primary to-accent px-16 pb-20 pt-14 text-white lg:flex"
      >
        <div className="flex items-center gap-3.5">
          <Logo size={48} />
          <div>
            <p className="text-2xl font-extrabold tracking-wide">FTS</p>
            <p className="text-[13px] font-medium text-tint-200">Fleet Tracking System</p>
          </div>
        </div>
        <RouteLine />
        <div className="flex flex-col gap-6">
          <p className="max-w-md text-[44px] font-bold leading-[1.15]">Safe trips start with the right vehicle.</p>
          <ul className="flex flex-col gap-4">
            {FEATURES.map((feature) => (
              <li key={feature.text} className="flex items-center gap-3.5 text-[15px] font-semibold">
                <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-white/15 text-tint-200">
                  <Icon name={feature.icon} size={20} />
                </span>
                {feature.text}
              </li>
            ))}
          </ul>
        </div>
      </section>

      <main className="flex flex-1 items-center justify-center p-6">
        <form ref={formRef} onSubmit={onSubmit} noValidate className="flex w-full max-w-[380px] flex-col gap-5">
          <div className="flex flex-col items-center gap-1.5 text-center">
            <Logo size={60} />
            <h1 className="mt-2 text-4xl font-extrabold tracking-wide text-navy">FTS</h1>
            <p className="text-[15px] font-semibold text-primary">Fleet Tracking System</p>
            <p className="mt-3 text-sm text-slate-600">Sign in to your account</p>
          </div>

          {notice && !error && (
            <Banner tone="info" title={notice.title}>
              {notice.detail}
            </Banner>
          )}

          <Input
            label="Email"
            type="email"
            autoComplete="username"
            autoFocus
            value={email}
            error={fieldErrors.email}
            onChange={(e) => setEmail(e.target.value)}
          />
          <PasswordInput
            label="Password"
            autoComplete="current-password"
            value={password}
            error={fieldErrors.password}
            onChange={(e) => setPassword(e.target.value)}
          />

          {/* Release 1 sends no email (ADR-006), so there is no reset link: the fleet manager manages the accounts. */}
          <button
            type="button"
            aria-expanded={forgot}
            onClick={() => setForgot(!forgot)}
            className="-mt-2 self-end py-1 text-[13px] font-semibold text-primary hover:underline"
          >
            Forgot your password?
          </button>
          {forgot && (
            <Banner tone="info" title="Ask your fleet manager">
              A fleet manager can set a new password for you. Tell them the email you sign in with. FTS does not send reset emails.
            </Banner>
          )}

          {mockRolePicker && (
            <div className="flex flex-col gap-2 rounded-[10px] border border-dashed border-amber-500 bg-amber-50 p-3">
              <label htmlFor="mock-role" className="text-[13px] font-semibold text-amber-800">
                Role (Prism mock only)
              </label>
              <select
                id="mock-role"
                value={mockRole}
                onChange={(e) => setMockRole(e.target.value as Role)}
                className="rounded-lg border border-line bg-white px-3 py-2 text-sm"
              >
                {(Object.keys(ROLE_LABEL) as Role[]).map((role) => (
                  <option key={role} value={role}>
                    {ROLE_LABEL[role]}
                  </option>
                ))}
              </select>
            </div>
          )}

          {error && (
            <Banner tone="danger" title={error.title}>
              {error.detail}
            </Banner>
          )}

          <Button type="submit" loading={loading}>
            Sign in
          </Button>
        </form>
      </main>
    </div>
  );
}

