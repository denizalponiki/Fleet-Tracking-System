import { useEffect, useMemo, useRef, useState, type FormEvent } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { api } from '../api/client';
import { problemMessage } from '../api/problem';
import { Banner } from '../components/Banner';
import { LoadError } from '../components/LoadError';
import { Button } from '../components/Button';
import { Chip } from '../components/Chip';
import { Input } from '../components/Input';
import { label } from '../components/labels';
import { NumberInput } from '../components/NumberInput';
import { PageHeader } from '../components/PageHeader';
import { Select } from '../components/Select';
import { statusTone } from '../components/status';
import { Plate, PlateText } from '../components/Plate';
import { useOpenAlerts } from '../maintenance/openAlerts';
import {
  km,
  today,
  validateService,
  type MaintenanceAlert,
  type MaintenanceRecord,
  type MaintenanceRule,
  type ServiceErrors,
  type ServiceForm,
} from './maintenance';
import { odometerDoubt, useSecondLook } from './secondLook';
import type { Vehicle } from './vehicles';

type Message = { title: string; detail: string };
const UNREACHABLE: Message = { title: 'Server not reachable', detail: 'Check your connection and try again.' };

/** US-43 · Screen M2 (Figma): record a completed service; its alerts are resolved and the vehicle released. */
export function RecordServicePage() {
  const [params] = useSearchParams();
  const { refresh } = useOpenAlerts();
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [rules, setRules] = useState<MaintenanceRule[] | null>([]);
  const [alerts, setAlerts] = useState<MaintenanceAlert[]>([]);
  const [loadError, setLoadError] = useState<Message | null>(null);
  const [form, setForm] = useState<ServiceForm>(() => ({
    vehicleId: params.get('vehicleId') ?? '',
    ruleCodes: params.get('rule') ? [params.get('rule')!] : [],
    odometerKm: '',
    performedAt: today(),
    cost: '',
    workshop: '',
    notes: '',
  }));
  const [errors, setErrors] = useState<ServiceErrors>({});
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<Message | null>(null);
  const [saved, setSaved] = useState<{ record: MaintenanceRecord; plate: string } | null>(null);
  const formRef = useRef<HTMLFormElement>(null);

  useEffect(() => {
    let active = true;
    Promise.all([
      api.GET('/vehicles', { params: { query: { size: 100 } } }),
      api.GET('/maintenance/rules').catch(() => null),
      api.GET('/maintenance/alerts', { params: { query: { status: 'OPEN', size: 100 } } }),
    ])
      .then(([v, r, a]) => {
        if (!active) return;
        if (!v.data) {
          setLoadError(problemMessage(v.error, 'The vehicles could not be loaded.'));
          return;
        }
        setVehicles(v.data.content);
        // Without the rule list (e.g. the endpoint is not deployed yet) the rules of the chosen
        // vehicle are read from GET /vehicles/{id}/maintenance-status below.
        setRules(Array.isArray(r?.data) ? r.data.filter((rule) => rule.active) : null);
        setAlerts(a.data?.content ?? []);
      })
      .catch(() => active && setLoadError(UNREACHABLE));
    return () => {
      active = false;
    };
  }, []);

  // Fallback rule list: the evaluations of the chosen vehicle (same codes and names).
  const [vehicleRules, setVehicleRules] = useState<{ code: string; name: string }[]>([]);
  useEffect(() => {
    if (rules !== null || !form.vehicleId) return;
    let active = true;
    api
      .GET('/vehicles/{vehicleId}/maintenance-status', { params: { path: { vehicleId: form.vehicleId } } })
      .then(({ data }) => {
        if (active) setVehicleRules((data?.evaluations ?? []).map((e) => ({ code: e.ruleCode, name: e.ruleName })));
      })
      .catch(() => active && setVehicleRules([]));
    return () => {
      active = false;
    };
  }, [rules, form.vehicleId]);
  const ruleChoices = rules ?? vehicleRules;

  const vehicle = vehicles.find((v) => v.id === form.vehicleId);

  // Pre-fill the odometer with the vehicle's mileage once it is known.
  useEffect(() => {
    if (vehicle) setForm((f) => (f.odometerKm ? f : { ...f, odometerKm: String(vehicle.odometerKm) }));
  }, [vehicle]);

  // The alert the officer came from, or else every open alert of the chosen vehicle.
  const linkedAlerts = useMemo(() => {
    const forVehicle = alerts.filter((a) => a.vehicleId === form.vehicleId);
    const fromLink = forVehicle.find((a) => a.id === params.get('alert'));
    return fromLink ? [fromLink] : forVehicle;
  }, [alerts, form.vehicleId, params]);

  const secondLook = useSecondLook([odometerDoubt(form.odometerKm, vehicle?.odometerKm)]);

  function update<K extends keyof ServiceForm>(key: K, value: ServiceForm[K]) {
    setForm((f) => ({ ...f, [key]: value, ...(key === 'vehicleId' ? { odometerKm: '' } : {}) }));
    setErrors((e) => ({ ...e, [key]: undefined }));
  }

  function toggleRule(code: string, on: boolean) {
    update('ruleCodes', on ? [...form.ruleCodes, code] : form.ruleCodes.filter((c) => c !== code));
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    const found = validateService(form, vehicle, today());
    setErrors(found);
    if (Object.keys(found).length > 0) {
      requestAnimationFrame(() => formRef.current?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus());
      return;
    }
    if (secondLook.holdBack()) return;
    setSaving(true);
    setError(null);
    try {
      const { data, error: problem } = await api.POST('/maintenance/records', {
        body: {
          vehicleId: form.vehicleId,
          ruleCodes: form.ruleCodes,
          odometerKm: Number(form.odometerKm),
          performedAt: form.performedAt,
          ...(form.cost.trim() ? { cost: Number(form.cost) } : {}),
          ...(form.workshop.trim() ? { workshop: form.workshop.trim() } : {}),
          ...(form.notes.trim() ? { notes: form.notes.trim() } : {}),
        },
      });
      if (data) {
        setSaved({ record: data, plate: vehicle?.plate ?? '' });
        setAlerts((list) => list.filter((a) => !data.resolvedAlertIds.includes(a.id)));
        refresh();
      } else setError(problemMessage(problem, 'The service could not be recorded.'));
    } catch {
      setError(UNREACHABLE);
    } finally {
      setSaving(false);
    }
  }

  if (saved) {
    const { record, plate } = saved;
    const resolved = record.resolvedAlertIds.length;
    return (
      <div className="mx-auto flex w-full max-w-[760px] flex-col gap-6">
        <PageHeader title="Service recorded" subtitle="The alerts of the serviced rules are resolved." />
        <div className="flex flex-col gap-6">
          <Banner tone="success" title="Service recorded">
            {plate} is {label(record.vehicleStatus).toLowerCase()}
            {record.vehicleStatus === 'AVAILABLE' ? ' again' : ''}. {resolved === 1 ? '1 alert was resolved.' : `${resolved} alerts were resolved.`}
          </Banner>
          <div className="flex flex-wrap items-center gap-3 rounded-xl bg-white px-4 py-3 shadow-card">
            <span className="text-sm font-semibold text-navy">Vehicle status</span>
            <Chip tone={statusTone(record.vehicleStatus)}>{label(record.vehicleStatus)}</Chip>
            {record.vehicleStatus !== 'AVAILABLE' && (
              <span className="text-[13px] text-slate-600">Another rule of this vehicle is still due.</span>
            )}
          </div>
          <div className="flex flex-wrap gap-3">
            <Link to="/maintenance/alerts" className="inline-flex rounded-[10px] bg-primary px-[18px] py-3 text-sm font-semibold text-white hover:bg-primary-dark">
              Back to alerts
            </Link>
            <button
              type="button"
              onClick={() => {
                setSaved(null);
                setForm((f) => ({ ...f, ruleCodes: [], odometerKm: '', cost: '', workshop: '', notes: '' }));
              }}
              className="inline-flex rounded-[10px] border border-tint-300 bg-white px-[18px] py-3 text-sm font-semibold text-navy hover:bg-tint-100"
            >
              Record another service
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <>
      <PageHeader title="Record service" subtitle="Record a completed service to resolve its alerts and release the vehicle." />

      {loadError && (
        <div className="max-w-[720px]">
          <LoadError title={loadError.title} detail={loadError.detail} />
        </div>
      )}

      <div className="grid grid-cols-1 items-start gap-6 xl:grid-cols-[minmax(0,1fr)_360px]">
        <form ref={formRef} noValidate onSubmit={submit} className="rounded-2xl bg-white p-6 shadow-card">
          <h2 className="text-lg font-semibold text-navy">Service details</h2>
          <div className="mt-4 grid grid-cols-1 gap-x-4 gap-y-5 md:grid-cols-2">
            <Select className="md:col-span-2" label="Vehicle" error={errors.vehicleId} value={form.vehicleId} onChange={(e) => update('vehicleId', e.target.value)}>
              <option value="">Select a vehicle…</option>
              {vehicles.map((v) => (
                <option key={v.id} value={v.id}>
                  {v.plate} · {label(v.type)} · {label(v.status)}
                </option>
              ))}
            </Select>

            <fieldset className="md:col-span-2" aria-describedby={errors.ruleCodes ? 'rules-error' : undefined}>
              <legend className="text-[13px] font-semibold text-navy">Rules serviced</legend>
              <div className="mt-2 flex flex-wrap gap-3">
                {ruleChoices.length === 0 && (
                  <p className="text-sm text-slate-600">{form.vehicleId ? 'Loading the rules of this vehicle…' : 'Choose a vehicle to see its rules.'}</p>
                )}
                {ruleChoices.map((rule) => {
                  const on = form.ruleCodes.includes(rule.code);
                  return (
                    <label
                      key={rule.code}
                      className={`flex cursor-pointer items-center gap-2 rounded-[10px] border px-4 py-2.5 text-sm font-medium ${
                        on ? 'border-primary bg-tint-100 text-navy' : errors.ruleCodes ? 'border-red-300 text-slate-700' : 'border-line text-slate-700'
                      }`}
                    >
                      <input type="checkbox" className="h-4 w-4 accent-primary" checked={on} onChange={(e) => toggleRule(rule.code, e.target.checked)} />
                      {label(rule.code)}
                      <span className="sr-only"> ({rule.name})</span>
                    </label>
                  );
                })}
              </div>
              {errors.ruleCodes && (
                <p id="rules-error" className="mt-2 text-xs text-red-600">
                  {errors.ruleCodes}
                </p>
              )}
            </fieldset>

            <NumberInput
              label="Odometer (km)"
              helper={vehicle ? `At least the vehicle's mileage (${km(vehicle.odometerKm)})` : undefined}
              error={errors.odometerKm}
              value={form.odometerKm}
              onChange={(e) => update('odometerKm', e.target.value)}
            />
            <Input type="date" label="Service date" max={today()} error={errors.performedAt} value={form.performedAt} onChange={(e) => update('performedAt', e.target.value)} />
            <NumberInput decimals={2} label="Cost (TRY, optional)" error={errors.cost} value={form.cost} onChange={(e) => update('cost', e.target.value)} />
            <Input label="Workshop (optional)" maxLength={120} error={errors.workshop} value={form.workshop} onChange={(e) => update('workshop', e.target.value)} />
            <Input className="md:col-span-2" label="Notes (optional)" maxLength={1000} error={errors.notes} value={form.notes} onChange={(e) => update('notes', e.target.value)} />
          </div>

          {secondLook.notice}

          {error && (
            <div className="mt-5">
              <Banner tone="danger" title={error.title}>
                {error.detail}
              </Banner>
            </div>
          )}

          <div className="mt-6 flex flex-wrap gap-3">
            <Button type="submit" loading={saving} disabled={loadError != null}>
              Save service record
            </Button>
            <Link to="/maintenance/alerts" className="inline-flex items-center rounded-[10px] border border-tint-300 bg-white px-[18px] py-3 text-sm font-semibold text-navy hover:bg-tint-100">
              Cancel
            </Link>
          </div>
        </form>

        <aside className="flex flex-col gap-6">
          <section aria-labelledby="linked-title" className="rounded-2xl bg-white p-6 shadow-card">
            <h2 id="linked-title" className="text-lg font-semibold text-navy">
              {linkedAlerts.length > 1 ? 'Open alerts of this vehicle' : 'Linked alert'}
            </h2>
            {linkedAlerts.length === 0 ? (
              <p className="mt-3 text-sm text-slate-600">{form.vehicleId ? 'This vehicle has no open alert.' : 'Choose a vehicle to see its open alerts.'}</p>
            ) : (
              linkedAlerts.map((a) => (
                <div key={a.id} data-testid="linked-alert" className="mt-3">
                  <div className="flex flex-wrap items-center gap-2">
                    <Plate>{a.plate}</Plate>
                    <Chip tone={statusTone(a.level)}>{label(a.level)}</Chip>
                    <Chip tone="danger">{label(a.status)}</Chip>
                  </div>
                  <p className="mt-2 text-sm text-slate-700">
                    {label(a.ruleCode)}: <PlateText>{a.message}</PlateText>
                  </p>
                </div>
              ))
            )}
          </section>
          <section aria-labelledby="after-title" className="rounded-2xl bg-white p-6 shadow-card">
            <h2 id="after-title" className="text-lg font-semibold text-navy">
              After saving
            </h2>
            <p className="mt-3 text-sm text-slate-700">The open alerts of the ticked rules are resolved.</p>
            <p className="mt-2 text-sm text-slate-700">The vehicle becomes available again only if no other rule is still due.</p>
          </section>
        </aside>
      </div>
    </>
  );
}
