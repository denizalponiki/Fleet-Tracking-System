import { useRef, useState, type FormEvent } from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import type { Role } from '../api/client';
import { useAuth } from '../auth/useAuth';
import { Banner } from '../components/Banner';
import { Button } from '../components/Button';
import { Icon, type IconName } from '../components/Icon';
import { Input } from '../components/Input';
import { Logo } from '../components/Logo';
import { canAccess, homePath, ROLE_LABEL } from '../navigation/nav';
import { MOCK_ROLE_PICKER, validateLogin, type FieldErrors } from './login';

const FEATURES: { text: string; icon: IconName }[] = [
  { text: 'Only safe vehicles are recommended', icon: 'shield-check' },
  { text: 'Maintenance alerts from real mileage', icon: 'gauge' },
  { text: 'Share rides to the same destination', icon: 'users' },
];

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
  const formRef = useRef<HTMLFormElement>(null);

  /** Moves keyboard focus to the first field with an error, so it is announced and can be fixed at once. */
  function focusFirstInvalid() {
    requestAnimationFrame(() => formRef.current?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus());
  }

  if (user) {
    // Go back to the page that asked for sign-in if the role may open it, otherwise to the role's first page.
    const from = (location.state as { from?: string } | null)?.from;
    return <Navigate to={from && canAccess(user.role, from) ? from : homePath(user.role)} replace />;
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
        className="relative hidden w-[52%] flex-col justify-between overflow-hidden bg-gradient-to-br from-navy via-primary to-accent px-16 py-14 text-white lg:flex"
      >
        <div className="flex items-center gap-3.5">
          <Logo size={48} tone="dark" />
          <div>
            <p className="text-2xl font-extrabold tracking-wide">FTS</p>
            <p className="text-[13px] font-medium text-tint-200">Fleet Tracking System</p>
          </div>
        </div>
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
        <span />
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
            value={email}
            error={fieldErrors.email}
            onChange={(e) => setEmail(e.target.value)}
          />
          <Input
            label="Password"
            type="password"
            autoComplete="current-password"
            value={password}
            error={fieldErrors.password}
            onChange={(e) => setPassword(e.target.value)}
          />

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

