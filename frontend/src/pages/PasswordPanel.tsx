import { useRef, useState, type FormEvent } from 'react';
import { api } from '../api/client';
import { problemFieldErrors, problemMessage } from '../api/problem';
import { Banner } from '../components/Banner';
import { Button } from '../components/Button';
import { PasswordInput } from '../components/PasswordInput';
import { passwordError, type User } from './users';

type Message = { title: string; detail: string };

/** Release 1 sends no emails (ADR-006), so the fleet manager sets a new password for a user who forgot the old one. */
export function PasswordPanel({ user }: { user: User }) {
  const [open, setOpen] = useState(false);
  const [password, setPassword] = useState('');
  const [fieldError, setFieldError] = useState<string>();
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<Message | null>(null);
  const [saved, setSaved] = useState(false);
  const formRef = useRef<HTMLFormElement>(null);

  function close() {
    setOpen(false);
    setPassword('');
    setFieldError(undefined);
    setError(null);
  }

  function showFieldError(message: string) {
    setFieldError(message);
    requestAnimationFrame(() => formRef.current?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus());
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    const found = passwordError(password);
    if (found) {
      showFieldError(found);
      return;
    }
    setSaving(true);
    setError(null);
    try {
      const { error: problem, response } = await api.PUT('/users/{userId}/password', { params: { path: { userId: user.id } }, body: { password } });
      if (response.ok) {
        close();
        setSaved(true);
      } else {
        const { password: refused } = problemFieldErrors(problem);
        if (refused) showFieldError(refused);
        setError(problemMessage(problem, 'The password could not be changed.'));
      }
    } catch {
      setError({ title: 'Server not reachable', detail: 'Check your connection and try again.' });
    } finally {
      setSaving(false);
    }
  }

  return (
    <section aria-labelledby="password-title" className="rounded-2xl bg-white p-6 shadow-card">
      <h2 id="password-title" className="text-lg font-semibold text-navy">
        Password
      </h2>
      <p className="mt-1 text-sm text-slate-600">If {user.fullName} forgot the password, set a new one here.</p>
      {saved && (
        <div className="mt-4">
          <Banner tone="success" title="Password changed">
            {user.fullName} can sign in with the new password now. The old one no longer works.
          </Banner>
        </div>
      )}
      {open ? (
        <form ref={formRef} noValidate onSubmit={submit} aria-label="New password" className="mt-4 flex flex-col gap-4">
          <PasswordInput
            label="New password"
            autoComplete="new-password"
            autoFocus
            helper="At least 8 characters. Give it to the user in person."
            error={fieldError}
            value={password}
            onChange={(e) => {
              setPassword(e.target.value);
              setFieldError(undefined);
            }}
          />
          {error && (
            <Banner tone="danger" title={error.title}>
              {error.detail}
            </Banner>
          )}
          <div className="flex flex-wrap gap-3">
            <Button type="submit" loading={saving}>
              Save password
            </Button>
            <Button variant="secondary" disabled={saving} onClick={close}>
              Cancel
            </Button>
          </div>
        </form>
      ) : (
        <Button
          variant="secondary"
          className="mt-4"
          onClick={() => {
            setOpen(true);
            setSaved(false);
          }}
        >
          Set new password
        </Button>
      )}
    </section>
  );
}
