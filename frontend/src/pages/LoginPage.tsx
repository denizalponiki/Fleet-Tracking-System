import { useState, type FormEvent } from 'react';
import { Navigate, useNavigate } from 'react-router-dom';
import { useAuth } from '../auth/AuthContext';
import { Banner } from '../components/Banner';
import { Button } from '../components/Button';
import { Input } from '../components/Input';
import { homePath } from '../navigation/nav';

/** Minimal sign-in form. The full US-38 screen (S1 layout, field validation) follows in its own PR. */
export function LoginPage() {
  const { user, signIn } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<{ title: string; detail: string } | null>(null);
  const [loading, setLoading] = useState(false);

  if (user) return <Navigate to={homePath(user.role)} replace />;

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setLoading(true);
    const result = await signIn(email, password);
    setLoading(false);
    if (result) setError(result);
    else navigate('/', { replace: true });
  }

  return (
    <main className="flex min-h-screen items-center justify-center bg-page p-6">
      <form onSubmit={onSubmit} className="flex w-full max-w-sm flex-col gap-5 rounded-2xl bg-white p-8 shadow-card">
        <div className="text-center">
          <p className="text-4xl font-extrabold text-navy">FTS</p>
          <p className="text-sm font-semibold text-primary">Fleet Tracking System</p>
        </div>
        <Input label="Email" type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} />
        <Input label="Password" type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
        {error && <Banner tone="danger" title={error.title}>{error.detail}</Banner>}
        <Button type="submit" loading={loading}>
          Sign in
        </Button>
      </form>
    </main>
  );
}
