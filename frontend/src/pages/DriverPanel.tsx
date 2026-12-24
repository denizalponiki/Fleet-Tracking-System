import { useCallback, useRef, useState, type FormEvent } from 'react';
import { api } from '../api/client';
import { problemFieldErrors, problemMessage } from '../api/problem';
import { Banner } from '../components/Banner';
import { Button } from '../components/Button';
import { Chip } from '../components/Chip';
import { Input } from '../components/Input';
import { Select } from '../components/Select';
import { formatDay } from './maintenance';
import { Loaded } from './ReportParts';
import { useLoad } from './useLoad';
import { EMPTY_LICENSE, isExpired, LICENSE_CLASSES, validateLicense, type License, type LicenseClass, type LicenseForm, type User } from './users';

type Message = { title: string; detail: string };
const UNREACHABLE: Message = { title: 'Server not reachable', detail: 'Check your connection and try again.' };

function LicenseCard({ license, busy, onVerify }: { license: License; busy: boolean; onVerify: () => void }) {
  const expired = isExpired(license);
  return (
    <li data-testid="license" className="rounded-xl bg-field p-4">
      <div className="flex flex-wrap items-center gap-2">
        <p className="font-bold text-navy">Class {license.licenseClass}</p>
        {license.verified ? <Chip tone="success">Verified</Chip> : <Chip tone="warning">Not verified</Chip>}
        {expired && <Chip tone="danger">Expired</Chip>}
      </div>
      {license.licenseNumber && <p className="mt-1 text-sm text-slate-700">Number: {license.licenseNumber}</p>}
      <p className="text-sm text-slate-700">
        {formatDay(license.issuedAt)} – {formatDay(license.expiresAt)}
      </p>
      {!license.verified && !expired && (
        <Button variant="secondary" className="mt-3" loading={busy} onClick={onVerify}>
          Mark as verified<span className="sr-only">: class {license.licenseClass}</span>
        </Button>
      )}
    </li>
  );
}

/** US-03: a new licence starts as not verified. */
function LicenseFields({ driverId, onAdded, onClose }: { driverId: string; onAdded: (license: License) => void; onClose: () => void }) {
  const [form, setForm] = useState<LicenseForm>(EMPTY_LICENSE);
  const [errors, setErrors] = useState<Partial<Record<keyof LicenseForm, string>>>({});
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<Message | null>(null);
  const formRef = useRef<HTMLFormElement>(null);

  function update<K extends keyof LicenseForm>(key: K, value: LicenseForm[K]) {
    setForm((f) => ({ ...f, [key]: value }));
    setErrors((e) => ({ ...e, [key]: undefined }));
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    const found = validateLicense(form);
    setErrors(found);
    if (Object.keys(found).length > 0 || !form.licenseClass) {
      requestAnimationFrame(() => formRef.current?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus());
      return;
    }
    setSaving(true);
    setError(null);
    try {
      const { data, error: problem } = await api.POST('/drivers/{driverId}/licenses', {
        params: { path: { driverId } },
        body: { licenseClass: form.licenseClass, licenseNumber: form.licenseNumber.trim(), issuedAt: form.issuedAt, expiresAt: form.expiresAt },
      });
      if (data) {
        onAdded(data);
        return;
      }
      setErrors(problemFieldErrors(problem));
      setError(problemMessage(problem, 'The licence could not be added.'));
    } catch {
      setError(UNREACHABLE);
    }
    setSaving(false);
  }

  return (
    <form ref={formRef} noValidate onSubmit={submit} aria-label="New licence" className="flex flex-col gap-4 rounded-xl border border-line p-4">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Select label="Class" error={errors.licenseClass} value={form.licenseClass} onChange={(e) => update('licenseClass', e.target.value as LicenseClass | '')}>
          <option value="">Select…</option>
          {LICENSE_CLASSES.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </Select>
        <Input label="Licence number" maxLength={20} autoComplete="off" error={errors.licenseNumber} value={form.licenseNumber} onChange={(e) => update('licenseNumber', e.target.value)} />
        <Input label="Issued" type="date" error={errors.issuedAt} value={form.issuedAt} onChange={(e) => update('issuedAt', e.target.value)} />
        <Input label="Expires" type="date" error={errors.expiresAt} value={form.expiresAt} onChange={(e) => update('expiresAt', e.target.value)} />
      </div>
      {error && (
        <Banner tone="danger" title={error.title}>
          {error.detail}
        </Banner>
      )}
      <div className="flex flex-wrap gap-3">
        <Button type="submit" loading={saving}>
          Save licence
        </Button>
        <Button variant="secondary" disabled={saving} onClick={onClose}>
          Cancel
        </Button>
      </div>
    </form>
  );
}

function Licenses({ driverId, initial }: { driverId: string; initial: License[] }) {
  const [licenses, setLicenses] = useState(initial);
  const [verifyingId, setVerifyingId] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);
  const [error, setError] = useState<Message | null>(null);
  // The rule of `canDrive`: at least one verified licence that has not expired.
  const canDrive = licenses.some((l) => l.verified && !isExpired(l));

  async function verify(licenseId: string) {
    setVerifyingId(licenseId);
    setError(null);
    try {
      const { data, error: problem } = await api.POST('/drivers/{driverId}/licenses/{licenseId}/verify', { params: { path: { driverId, licenseId } } });
      if (data) setLicenses((list) => list.map((l) => (l.id === data.id ? data : l)));
      else setError(problemMessage(problem, 'The licence could not be verified.'));
    } catch {
      setError(UNREACHABLE);
    } finally {
      setVerifyingId(null);
    }
  }

  return (
    <div className="mt-4 flex flex-col gap-4">
      <p className="flex flex-wrap items-center gap-2 text-sm text-slate-700">
        {canDrive ? <Chip tone="success">Can drive</Chip> : <Chip tone="danger">Cannot drive</Chip>}
        {canDrive ? 'Has a verified, valid licence.' : 'Needs a verified, valid licence.'}
      </p>
      {licenses.length === 0 ? (
        <p className="text-sm text-slate-600">No licence on file.</p>
      ) : (
        <ul className="flex flex-col gap-3">
          {licenses.map((l) => (
            <LicenseCard key={l.id} license={l} busy={verifyingId === l.id} onVerify={() => verify(l.id)} />
          ))}
        </ul>
      )}
      {error && (
        <Banner tone="danger" title={error.title}>
          {error.detail}
        </Banner>
      )}
      {adding ? (
        <LicenseFields
          driverId={driverId}
          onClose={() => setAdding(false)}
          onAdded={(license) => {
            setLicenses((list) => [...list, license]);
            setAdding(false);
          }}
        />
      ) : (
        <button type="button" onClick={() => setAdding(true)} className="w-fit text-sm font-semibold text-primary underline-offset-2 hover:underline">
          + Add licence
        </button>
      )}
    </div>
  );
}

/** US-03 and US-04: the licences of one user. The manager checks the physical document before verifying. */
export function DriverPanel({ user }: { user: User }) {
  const request = useCallback(() => api.GET('/drivers/{driverId}', { params: { path: { driverId: user.id } } }), [user.id]);
  const load = useLoad(request, 'The driver profile could not be loaded.');
  return (
    <section aria-labelledby="driver-title" className="rounded-2xl bg-white p-6 shadow-card">
      <h2 id="driver-title" className="text-lg font-semibold text-navy">
        Driving licences · {user.fullName}
      </h2>
      <Loaded load={load} what="the licences" className="mt-3">
        {(profile) => (
          <>
            {(profile.employeeNo || profile.phone) && (
              <p className="mt-1 text-sm text-slate-600">{[profile.employeeNo && `Employee no: ${profile.employeeNo}`, profile.phone].filter(Boolean).join(' · ')}</p>
            )}
            <Licenses driverId={user.id} initial={profile.licenses} />
          </>
        )}
      </Loaded>
    </section>
  );
}
