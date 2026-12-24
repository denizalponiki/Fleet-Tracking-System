import { useCallback, useRef, useState, type FormEvent } from 'react';
import { api } from '../api/client';
import { problemFieldErrors, problemMessage } from '../api/problem';
import { Banner } from '../components/Banner';
import { Button } from '../components/Button';
import { label } from '../components/labels';
import { LoadError } from '../components/LoadError';
import { PageHeader } from '../components/PageHeader';
import { Select } from '../components/Select';
import { DamageFields } from './DamageFields';
import { EMPTY_DAMAGE, validateDamage, type DamageErrors, type DamageForm } from './handover';
import { useLoad } from './useLoad';
import { DamageHistory } from './VehicleHistory';
import { PAGE_SIZE } from './vehicles';

type Message = { title: string; detail: string };

/** US-28: damage found outside a pickup or return. The return checklist has its own damage section. */
export function DamageReportPage() {
  const request = useCallback(() => api.GET('/vehicles', { params: { query: { size: PAGE_SIZE } } }), []);
  const load = useLoad(request, 'The vehicles could not be loaded.');
  const vehicles = load.state === 'done' ? load.data.content : [];
  const [vehicleId, setVehicleId] = useState('');
  const [damage, setDamage] = useState<DamageForm>(EMPTY_DAMAGE);
  const [errors, setErrors] = useState<DamageErrors & { vehicleId?: string }>({});
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<Message | null>(null);
  const [saved, setSaved] = useState<{ text: string; count: number } | null>(null);
  const formRef = useRef<HTMLFormElement>(null);
  const vehicle = vehicles.find((v) => v.id === vehicleId);

  function focusFirstInvalid() {
    requestAnimationFrame(() => formRef.current?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus());
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    const found = { ...(vehicleId ? {} : { vehicleId: 'Choose the vehicle.' }), ...validateDamage(damage) };
    setErrors(found);
    if (Object.keys(found).length > 0 || !damage.area || !damage.severity) {
      focusFirstInvalid();
      return;
    }
    setSaving(true);
    setError(null);
    try {
      const { data, error: problem } = await api.POST('/damage-reports', {
        body: { vehicleId, area: damage.area, severity: damage.severity, description: damage.description.trim() },
      });
      if (data) {
        setSaved((s) => ({ text: `${vehicle?.plate}: ${label(data.area).toLowerCase()}, ${label(data.severity).toLowerCase()} damage.`, count: (s?.count ?? 0) + 1 }));
        setDamage(EMPTY_DAMAGE);
      } else {
        const fields = problemFieldErrors(problem);
        setErrors(fields);
        setError(problemMessage(problem, 'The damage could not be reported.'));
        if (Object.keys(fields).length > 0) focusFirstInvalid();
      }
    } catch {
      setError({ title: 'Server not reachable', detail: 'Check your connection and try again.' });
    } finally {
      setSaving(false);
    }
  }

  return (
    <>
      <PageHeader title="Report damage" subtitle="For damage you notice during a trip or on a parked vehicle. At the end of a trip, use the return checklist." />

      {load.state === 'error' && <LoadError title={load.title} detail={load.detail} onRetry={load.retry} />}
      {saved && (
        <Banner tone="success" title="Damage reported">
          {saved.text}
        </Banner>
      )}

      <div className="grid grid-cols-1 items-start gap-6 xl:grid-cols-2">
        <form ref={formRef} noValidate onSubmit={submit} className="rounded-2xl bg-white p-6 shadow-card">
          <h2 className="text-lg font-semibold text-navy">New damage report</h2>
          <div className="mt-4 grid grid-cols-1 gap-x-4 gap-y-5 md:grid-cols-2">
            <Select
              className="md:col-span-2"
              label="Vehicle"
              error={errors.vehicleId}
              value={vehicleId}
              onChange={(e) => {
                setVehicleId(e.target.value);
                setErrors((all) => ({ ...all, vehicleId: undefined }));
              }}
            >
              <option value="">Select a vehicle…</option>
              {vehicles.map((v) => (
                <option key={v.id} value={v.id}>
                  {v.plate} · {label(v.type)}
                </option>
              ))}
            </Select>
            <DamageFields
              damage={damage}
              errors={errors}
              onChange={(patch) => {
                setDamage((d) => ({ ...d, ...patch }));
                setErrors((all) => ({ ...all, ...Object.fromEntries(Object.keys(patch).map((key) => [key, undefined])) }));
              }}
            />
          </div>

          {error && (
            <div className="mt-5">
              <Banner tone="danger" title={error.title}>
                {error.detail}
              </Banner>
            </div>
          )}

          <div className="mt-6">
            <Button type="submit" loading={saving} disabled={load.state !== 'done'}>
              Send report
            </Button>
          </div>
        </form>

        {vehicle ? (
          <DamageHistory key={`${vehicle.id}-${saved?.count ?? 0}`} vehicleId={vehicle.id} plate={vehicle.plate} />
        ) : (
          <section aria-labelledby="damage-history-title" className="rounded-2xl bg-white p-6 shadow-card">
            <h2 id="damage-history-title" className="text-lg font-semibold text-navy">
              Damage history
            </h2>
            <p className="mt-2 text-sm text-slate-600">Choose a vehicle to see what was already reported.</p>
          </section>
        )}
      </div>
    </>
  );
}
