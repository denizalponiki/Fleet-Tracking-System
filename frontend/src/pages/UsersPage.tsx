import { useEffect, useRef, useState, type FormEvent } from 'react';
import { useSearchParams } from 'react-router-dom';
import { api } from '../api/client';
import { problemFieldErrors, problemMessage } from '../api/problem';
import { Banner } from '../components/Banner';
import { LoadError } from '../components/LoadError';
import { Button } from '../components/Button';
import { Chip } from '../components/Chip';
import { Input } from '../components/Input';
import { PageHeader } from '../components/PageHeader';
import { PasswordInput } from '../components/PasswordInput';
import { Select } from '../components/Select';
import { ROLE_LABEL } from '../navigation/nav';
import { DriverPanel } from './DriverPanel';
import { PasswordPanel } from './PasswordPanel';
import { EMPTY_USER, ROLES, validateUser, type Role, type User, type UserForm } from './users';

type Message = { title: string; detail: string };
type Load = { state: 'loading' } | ({ state: 'error' } & Message) | { state: 'done'; users: User[]; total: number };

const UNREACHABLE: Message = { title: 'Server not reachable', detail: 'Check your connection and try again.' };

/** US-02: the fleet manager creates an account with one of the three roles. */
function NewUserForm({ onCreated, onClose }: { onCreated: (user: User) => void; onClose: () => void }) {
  const [form, setForm] = useState<UserForm>(EMPTY_USER);
  const [errors, setErrors] = useState<Partial<Record<keyof UserForm, string>>>({});
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<Message | null>(null);
  const formRef = useRef<HTMLFormElement>(null);

  function update<K extends keyof UserForm>(key: K, value: UserForm[K]) {
    setForm((f) => ({ ...f, [key]: value }));
    setErrors((e) => ({ ...e, [key]: undefined }));
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    const found = validateUser(form);
    setErrors(found);
    if (Object.keys(found).length > 0) {
      requestAnimationFrame(() => formRef.current?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus());
      return;
    }
    setSaving(true);
    setError(null);
    try {
      const { data, error: problem } = await api.POST('/users', {
        body: {
          fullName: form.fullName.trim(),
          email: form.email.trim(),
          role: form.role,
          password: form.password,
          ...(form.department.trim() ? { department: form.department.trim() } : {}),
        },
      });
      if (data) {
        onCreated(data);
        return;
      }
      setErrors(problemFieldErrors(problem));
      setError(problemMessage(problem, 'The user could not be created.'));
    } catch {
      setError(UNREACHABLE);
    }
    setSaving(false);
  }

  return (
    <form ref={formRef} noValidate onSubmit={submit} aria-labelledby="new-user-title" className="rounded-2xl bg-white p-6 shadow-card">
      <h2 id="new-user-title" className="text-lg font-semibold text-navy">
        New user
      </h2>
      <div className="mt-4 grid grid-cols-1 gap-x-4 gap-y-5 md:grid-cols-2">
        <Input label="Full name" maxLength={100} autoComplete="off" error={errors.fullName} value={form.fullName} onChange={(e) => update('fullName', e.target.value)} />
        <Input label="Email" type="email" autoComplete="off" error={errors.email} value={form.email} onChange={(e) => update('email', e.target.value)} />
        <Select label="Role" error={errors.role} value={form.role} onChange={(e) => update('role', e.target.value as Role)}>
          {ROLES.map((role) => (
            <option key={role} value={role}>
              {ROLE_LABEL[role]}
            </option>
          ))}
        </Select>
        <Input label="Department (optional)" maxLength={100} error={errors.department} value={form.department} onChange={(e) => update('department', e.target.value)} />
        <PasswordInput
          label="First password"
          autoComplete="new-password"
          helper="At least 8 characters. Give it to the user in person."
          error={errors.password}
          value={form.password}
          onChange={(e) => update('password', e.target.value)}
        />
      </div>
      {error && (
        <div className="mt-5">
          <Banner tone="danger" title={error.title}>
            {error.detail}
          </Banner>
        </div>
      )}
      <div className="mt-6 flex flex-wrap gap-3">
        <Button type="submit" loading={saving}>
          Create user
        </Button>
        <Button variant="secondary" disabled={saving} onClick={onClose}>
          Cancel
        </Button>
      </div>
    </form>
  );
}

/** Supporting screen "Users & licence verification" (docs/ui_ux_flow_and_dashboard.md): US-02, US-03 and US-04 for the fleet manager. */
export function UsersPage() {
  const [load, setLoad] = useState<Load>({ state: 'loading' });
  const [filter, setFilter] = useState<Role | null>(null);
  const [adding, setAdding] = useState(false);
  const [created, setCreated] = useState<User | null>(null);
  const [query, setQuery] = useSearchParams();
  const selectedId = query.get('user');

  useEffect(() => {
    let active = true;
    api
      .GET('/users', { params: { query: { size: 100 } } })
      .then(({ data, error }) => {
        if (!active) return;
        if (data) setLoad({ state: 'done', users: data.content, total: data.page.totalElements });
        else setLoad({ state: 'error', ...problemMessage(error, 'The users could not be loaded.') });
      })
      .catch(() => active && setLoad({ state: 'error', ...UNREACHABLE }));
    return () => {
      active = false;
    };
  }, []);

  const users = load.state === 'done' ? load.users : [];
  const shown = filter ? users.filter((u) => u.role === filter) : users;
  const selected = users.find((u) => u.id === selectedId);

  return (
    <>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <PageHeader title="Users & licences" subtitle="Create accounts, set new passwords, and verify a driving licence after checking the document." />
        {load.state === 'done' && !adding && (
          <Button
            onClick={() => {
              setAdding(true);
              setCreated(null);
            }}
          >
            Add user
          </Button>
        )}
      </div>

      {load.state === 'loading' && (
        <p role="status" className="text-sm text-slate-600">
          Loading users…
        </p>
      )}
      {load.state === 'error' && (
        <LoadError title={load.title} detail={load.detail} />
      )}

      {created && (
        <Banner tone="success" title="User created">
          {created.fullName} can sign in as {ROLE_LABEL[created.role].toLowerCase()} with {created.email}.
        </Banner>
      )}

      {adding && load.state === 'done' && (
        <NewUserForm
          onClose={() => setAdding(false)}
          onCreated={(user) => {
            setLoad({ ...load, users: [user, ...load.users], total: load.total + 1 });
            setFilter(null);
            setAdding(false);
            setCreated(user);
          }}
        />
      )}

      {load.state === 'done' && (
        <>
          <div role="group" aria-label="Filter by role" className="flex w-fit max-w-full flex-wrap gap-1 rounded-xl bg-tint-100 p-1">
            {[null, ...ROLES].map((role) => (
              <button
                key={role ?? 'all'}
                type="button"
                aria-pressed={filter === role}
                onClick={() => setFilter(role)}
                className={`rounded-lg px-4 py-2 text-sm ${filter === role ? 'bg-white font-semibold text-navy shadow-sm' : 'text-slate-700 hover:bg-white/60'}`}
              >
                {role ? ROLE_LABEL[role] : 'All'} ({role ? users.filter((u) => u.role === role).length : users.length})
              </button>
            ))}
          </div>

          <div className="grid grid-cols-1 items-start gap-6 xl:grid-cols-[minmax(0,1fr)_420px]">
            <div className="overflow-hidden rounded-2xl bg-white shadow-card">
              <div role="region" aria-label="User list" tabIndex={0} className="relative overflow-x-auto">
                <table className="w-full min-w-[480px] text-sm">
                  <caption className="sr-only">Users</caption>
                  <thead className="bg-[#EAF3FA] text-left text-xs uppercase tracking-wide text-navy">
                    <tr>
                      <th scope="col" className="py-3 pl-6 pr-2 font-bold">User</th>
                      <th scope="col" className="px-2 py-3 font-bold">Role</th>
                      <th scope="col" className="px-2 py-3 font-bold">Department</th>
                      <th scope="col" className="py-3 pl-2 pr-6 font-bold">Details</th>
                    </tr>
                  </thead>
                  <tbody>
                    {shown.map((u) => (
                      <tr key={u.id} data-testid="user-row" className={`border-t border-line/60 ${u.id === selectedId ? 'bg-tint-100' : ''}`}>
                        <th scope="row" className="min-w-[140px] py-3.5 pl-6 pr-2 text-left font-normal">
                          <span className="block font-semibold text-navy [overflow-wrap:anywhere]">{u.fullName}</span>
                          <span className="block text-xs text-slate-600 [overflow-wrap:anywhere]">{u.email}</span>
                        </th>
                        <td className="whitespace-nowrap px-2 py-3.5">
                          <Chip tone={u.role === 'STAFF' ? 'neutral' : 'info'}>{ROLE_LABEL[u.role]}</Chip>
                        </td>
                        <td className="px-2 py-3.5 text-slate-700">{u.department || '—'}</td>
                        <td className="py-3.5 pl-2 pr-6">
                          <button
                            type="button"
                            aria-pressed={u.id === selectedId}
                            onClick={() => setQuery({ user: u.id })}
                            className="whitespace-nowrap rounded-[10px] border border-tint-300 bg-white px-3 py-2 text-sm font-semibold text-navy hover:bg-tint-100"
                          >
                            View<span className="sr-only"> {u.fullName}</span>
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              {shown.length === 0 && <p className="px-6 py-5 text-sm text-slate-600">No users with this role.</p>}
              {load.total > users.length && (
                <p className="border-t border-line/60 px-6 py-3 text-xs text-slate-600">
                  Showing the first {users.length} of {load.total} users.
                </p>
              )}
            </div>

            {selected ? (
              <div key={selected.id} className="flex min-w-0 flex-col gap-6">
                <DriverPanel user={selected} />
                <PasswordPanel user={selected} />
              </div>
            ) : (
              <section aria-labelledby="driver-title" className="rounded-2xl bg-white p-6 shadow-card">
                <h2 id="driver-title" className="text-lg font-semibold text-navy">
                  User details
                </h2>
                <p className="mt-2 text-sm text-slate-600">Choose a user to verify the licences or set a new password.</p>
              </section>
            )}
          </div>
        </>
      )}
    </>
  );
}
