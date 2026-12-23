import { useEffect, useRef, useState, type FormEvent } from 'react';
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
import { Stepper } from '../components/Stepper';
import {
  DAMAGE_AREAS,
  DAMAGE_SEVERITIES,
  EMPTY_DAMAGE,
  hasErrors,
  km,
  kmLimitText,
  MODE,
  validateHandover,
  type ChecklistTemplateItem,
  type DamageArea,
  type DamageSeverity,
  type DamageErrors,
  type DamageForm,
  type HandoverErrors,
  type HandoverForm,
  type HandoverMode,
  type HandoverRecord,
  type Reservation,
  type ReturnResult,
} from './handover';
import { odometerDoubt, useSecondLook } from './secondLook';
import { formatRange, TRIP_STEPS } from './trip';

type Message = { title: string; detail: string };
const UNREACHABLE: Message = { title: 'Server not reachable', detail: 'Check your connection and try again.' };

const LINK_PRIMARY =
  'inline-flex items-center justify-center rounded-[10px] bg-primary px-[18px] py-3 text-sm font-semibold text-white hover:bg-primary-dark';
const LINK_SECONDARY =
  'inline-flex items-center justify-center rounded-[10px] border border-tint-300 bg-white px-[18px] py-3 text-sm font-semibold text-navy hover:bg-tint-100';

const TEXT = {
  pickup: {
    title: 'Pickup checklist',
    subtitle: 'Check the vehicle and record the odometer and fuel level before you drive.',
    submit: 'Confirm pickup',
    choose: 'Choose the reservation you are picking up.',
    none: 'You have no confirmed reservation to pick up.',
    start: 'Start pickup',
  },
  return: {
    title: 'Return checklist',
    subtitle: "Record the mileage and the vehicle's condition when you bring it back.",
    submit: 'Confirm return',
    choose: 'Choose the reservation you are returning.',
    none: 'You have no active trip to return.',
    start: 'Start return',
  },
} as const;

/* ---------- Choosing the reservation ---------- */

function ReservationPicker({ mode, onPick }: { mode: HandoverMode; onPick: (id: string) => void }) {
  const [state, setState] = useState<{ list?: Reservation[]; error?: Message }>({});

  useEffect(() => {
    let active = true;
    api
      .GET('/reservations', { params: { query: { status: MODE[mode].status } } })
      .then(({ data, error }) => {
        if (!active) return;
        if (data) setState({ list: data.content });
        else setState({ error: problemMessage(error, 'Your reservations could not be loaded.') });
      })
      .catch(() => active && setState({ error: UNREACHABLE }));
    return () => {
      active = false;
    };
  }, [mode]);

  if (state.error) {
    return (
      <div>
        <LoadError title={state.error.title} detail={state.error.detail} />
      </div>
    );
  }
  if (!state.list) {
    return (
      <p role="status" className="text-sm text-slate-600">
        Loading your reservations…
      </p>
    );
  }
  if (state.list.length === 0) {
    return (
      <div className="flex flex-col items-start gap-4 rounded-2xl bg-white p-6 shadow-card">
        <p className="text-[15px] text-slate-700">{TEXT[mode].none}</p>
        <Link to="/trips/new" className={LINK_SECONDARY}>
          New trip request
        </Link>
      </div>
    );
  }
  return (
    <section aria-labelledby="pick-title" className="rounded-2xl bg-white p-6 shadow-card">
      <h2 id="pick-title" className="text-lg font-semibold text-slate-900">
        {TEXT[mode].choose}
      </h2>
      <ul className="mt-4 flex flex-col gap-3">
        {state.list.map((r) => (
          <li key={r.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-line bg-field p-4">
            <div>
              <p className="font-semibold text-slate-900">
                {r.vehicle.plate} · {r.destination.name}
              </p>
              <p className="text-sm text-slate-600">{formatRange(r.startAt, r.endAt)}</p>
            </div>
            <Button onClick={() => onPick(r.id)}>
              {TEXT[mode].start}
              <span className="sr-only"> for {r.vehicle.plate}</span>
            </Button>
          </li>
        ))}
      </ul>
    </section>
  );
}

/** A pickup this long before the planned start is probably the wrong reservation. */
const EARLY_PICKUP_MS = 12 * 60 * 60 * 1000;

/* ---------- S6 / S7 · Checklist form ---------- */

function DamageFields({
  index,
  damage,
  errors,
  onChange,
  onRemove,
}: {
  index: number;
  damage: DamageForm;
  errors?: DamageErrors;
  onChange: (patch: Partial<DamageForm>) => void;
  onRemove: () => void;
}) {
  return (
    <fieldset className="grid grid-cols-1 gap-4 rounded-xl border border-line p-4 md:grid-cols-2">
      <legend className="px-1 text-sm font-semibold text-navy">Damage {index + 1}</legend>
      <Select label="Area" error={errors?.area} value={damage.area} onChange={(e) => onChange({ area: e.target.value as DamageForm['area'] })}>
        <option value="">Select area</option>
        {DAMAGE_AREAS.map((area) => (
          <option key={area} value={area}>
            {label(area)}
          </option>
        ))}
      </Select>
      <Select
        label="Severity"
        helper="A severe damage takes the vehicle out of service."
        error={errors?.severity}
        value={damage.severity}
        onChange={(e) => onChange({ severity: e.target.value as DamageForm['severity'] })}
      >
        <option value="">Select severity</option>
        {DAMAGE_SEVERITIES.map((severity) => (
          <option key={severity} value={severity}>
            {label(severity)}
          </option>
        ))}
      </Select>
      <Input
        className="md:col-span-2"
        label="Description"
        helper="3–500 characters"
        maxLength={500}
        error={errors?.description}
        value={damage.description}
        onChange={(e) => onChange({ description: e.target.value })}
      />
      <div className="md:col-span-2">
        <button type="button" onClick={onRemove} className="text-sm font-semibold text-red-700 underline-offset-2 hover:underline">
          Remove damage {index + 1}
        </button>
      </div>
    </fieldset>
  );
}

function ChecklistForm({
  mode,
  reservation,
  items,
  submitting,
  error,
  onSubmit,
}: {
  mode: HandoverMode;
  reservation: Reservation;
  items: ChecklistTemplateItem[];
  submitting: boolean;
  error: Message | null;
  onSubmit: (form: HandoverForm) => void;
}) {
  const minOdometer = mode === 'pickup' ? reservation.vehicle.odometerKm : (reservation.pickupOdometerKm ?? reservation.vehicle.odometerKm);
  const [form, setForm] = useState<HandoverForm>({
    odometerKm: mode === 'pickup' ? String(reservation.vehicle.odometerKm) : '',
    fuelLevelPercent: '',
    checked: [],
    damages: [],
  });
  const [errors, setErrors] = useState<HandoverErrors>({});
  const secondLook = useSecondLook([odometerDoubt(form.odometerKm, minOdometer)]);
  const early = mode === 'pickup' && new Date(reservation.startAt).getTime() - Date.now() > EARLY_PICKUP_MS;
  const formRef = useRef<HTMLFormElement>(null);

  function submit(event: FormEvent) {
    event.preventDefault();
    const found = validateHandover(form, items, minOdometer);
    setErrors(found);
    if (hasErrors(found)) {
      requestAnimationFrame(() =>
        formRef.current?.querySelector<HTMLElement>('[aria-invalid="true"], [data-invalid="true"] input')?.focus(),
      );
      return;
    }
    if (secondLook.holdBack()) return;
    onSubmit(form);
  }

  function toggle(code: string, ok: boolean) {
    setForm((f) => ({ ...f, checked: ok ? [...f.checked, code] : f.checked.filter((c) => c !== code) }));
    setErrors((e) => ({ ...e, items: undefined }));
  }

  function changeDamage(index: number, patch: Partial<DamageForm>) {
    setForm((f) => ({ ...f, damages: f.damages.map((d, i) => (i === index ? { ...d, ...patch } : d)) }));
  }

  return (
    <form ref={formRef} noValidate onSubmit={submit} className="rounded-2xl bg-white p-6 shadow-card">
      <h2 className="text-lg font-semibold text-slate-900">{TEXT[mode].title}</h2>
      <p className="mt-1 text-sm text-slate-600">
        {reservation.vehicle.plate} · {reservation.destination.name} · {formatRange(reservation.startAt, reservation.endAt)}
      </p>

      {early && (
        <div className="mt-4">
          <Banner title="This trip has not started yet">It is planned for {formatRange(reservation.startAt, reservation.endAt)}. Continue only if you take the vehicle now.</Banner>
        </div>
      )}

      <div className="mt-4 grid grid-cols-1 gap-x-4 gap-y-5 md:grid-cols-2">
        <NumberInput
          label="Odometer (km)"
          helper={mode === 'pickup' ? `Must be ≥ current vehicle odometer (${km(minOdometer)})` : `Must be ≥ pickup odometer (${km(minOdometer)})`}
          error={errors.odometerKm}
          value={form.odometerKm}
          onChange={(e) => setForm((f) => ({ ...f, odometerKm: e.target.value }))}
        />
        <NumberInput
          maxDigits={3}
          label="Fuel level (%)"
          helper="0–100"
          error={errors.fuelLevelPercent}
          value={form.fuelLevelPercent}
          onChange={(e) => setForm((f) => ({ ...f, fuelLevelPercent: e.target.value }))}
        />
      </div>

      <fieldset className="mt-6" aria-describedby={errors.items ? 'items-error' : undefined} data-invalid={errors.items ? true : undefined}>
        <legend className="text-sm font-semibold text-slate-900">Vehicle checklist</legend>
        <p className="mt-1 text-xs text-slate-500">Tick each item you checked. Required items must be ticked.</p>
        <ul className="mt-3 flex flex-col gap-2">
          {items.map((item) => (
            <li key={item.code}>
              <label
                className={`flex cursor-pointer items-center gap-3 rounded-lg px-4 py-3 ${
                  errors.items && item.required && !form.checked.includes(item.code) ? 'bg-red-50 ring-1 ring-red-300' : 'bg-field'
                }`}
              >
                <input
                  type="checkbox"
                  className="h-5 w-5 accent-primary"
                  checked={form.checked.includes(item.code)}
                  onChange={(e) => toggle(item.code, e.target.checked)}
                />
                <span className="text-[15px] text-slate-900">{item.label}</span>
                <span className="text-xs text-slate-500">
                  {item.required ? 'Required' : 'Optional'}
                </span>
              </label>
            </li>
          ))}
        </ul>
        {errors.items && (
          <p id="items-error" className="mt-2 text-xs text-red-600">
            {errors.items}
          </p>
        )}
      </fieldset>

      {mode === 'return' && (
        <section aria-labelledby="damage-title" className="mt-6 flex flex-col gap-4 rounded-xl border border-line p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 id="damage-title" className="text-sm font-semibold text-navy">
              Report damage (optional)
            </h3>
            <button
              type="button"
              onClick={() => setForm((f) => ({ ...f, damages: [...f.damages, EMPTY_DAMAGE] }))}
              className="text-sm font-semibold text-primary underline-offset-2 hover:underline"
            >
              {form.damages.length === 0 ? '+ Add damage' : '+ Add another damage'}
            </button>
          </div>
          {form.damages.length === 0 && <p className="text-sm text-slate-600">No damage reported.</p>}
          {form.damages.map((damage, index) => (
            <DamageFields
              key={index}
              index={index}
              damage={damage}
              errors={errors.damages?.[index]}
              onChange={(patch) => changeDamage(index, patch)}
              onRemove={() => {
                setForm((f) => ({ ...f, damages: f.damages.filter((_, i) => i !== index) }));
                setErrors((e) => ({ ...e, damages: undefined }));
              }}
            />
          ))}
        </section>
      )}

      {secondLook.notice}

      {error && (
        <div className="mt-5">
          <Banner tone="danger" title={error.title}>
            {error.detail}
          </Banner>
        </div>
      )}

      <div className="mt-6 flex flex-wrap gap-3">
        <Button type="submit" loading={submitting}>
          {TEXT[mode].submit}
        </Button>
        <Link to="/reservations" className={LINK_SECONDARY}>
          Back
        </Link>
      </div>
    </form>
  );
}

/* ---------- After pickup ---------- */

function PickupDone({ reservation, record }: { reservation: Reservation; record: HandoverRecord }) {
  return (
    <div className="flex flex-col gap-6">
      <Banner tone="success" title="Pickup recorded">
        {reservation.vehicle.plate}: {km(record.odometerKm)}, fuel {record.fuelLevelPercent}%. Reservation status: active. Have a safe trip.
      </Banner>
      <div className="flex flex-wrap gap-3">
        <Link to={`/handover/return?reservation=${reservation.id}`} className={LINK_PRIMARY}>
          Go to return checklist
        </Link>
        <Link to="/reservations" className={LINK_SECONDARY}>
          Back to my reservations
        </Link>
      </div>
    </div>
  );
}

/* ---------- S8 / S8b · Return result ---------- */

function ReturnResultView({ reservation, result, damages }: { reservation: Reservation; result: ReturnResult; damages: DamageForm[] }) {
  const severe = damages.filter((d) => d.severity === 'SEVERE');
  return (
    <div className="flex flex-col gap-6">
      <Banner tone="success" title="Vehicle returned">
        Trip distance: {km(result.tripKm)}. Reservation status: completed.
      </Banner>

      {result.kmLimitExceeded && (
        <Banner tone="warning" title="Km limit exceeded">
          {kmLimitText(result.tripKm, reservation.estimatedKm)}
        </Banner>
      )}

      {result.maintenanceAlerts.length > 0 && (
        <section aria-labelledby="alerts-title" className="rounded-2xl bg-white p-6 shadow-card">
          <h2 id="alerts-title" className="text-lg font-semibold text-slate-900">
            Maintenance alert raised on return
          </h2>
          <ul className="mt-3 flex flex-col gap-4">
            {result.maintenanceAlerts.map((alert) => (
              <li key={alert.id} data-testid="alert">
                <div className="flex flex-wrap items-center gap-3">
                  <p className="text-xl font-bold text-slate-900">{alert.plate}</p>
                  <Chip tone={statusTone(alert.level)}>{label(alert.level)}</Chip>
                  <Chip tone={alert.status === 'OPEN' ? 'danger' : 'neutral'}>{label(alert.status)}</Chip>
                </div>
                <p className="mt-1 text-sm text-slate-600">
                  {label(alert.ruleCode)}
                  {alert.odometerKmAtAlert != null && ` · odometer at alert: ${km(alert.odometerKmAtAlert)}`}
                </p>
                <p className={`mt-2 text-[15px] ${alert.level === 'DUE' ? 'text-red-700' : 'text-amber-800'}`}>{alert.message}</p>
              </li>
            ))}
          </ul>
        </section>
      )}

      {severe.length > 0 && (
        <section aria-labelledby="damage-result-title" className="rounded-2xl bg-white p-6 shadow-card">
          <h2 id="damage-result-title" className="text-lg font-semibold text-slate-900">
            Damage reported on return
          </h2>
          {severe.map((d, i) => (
            <div key={i} className="mt-3">
              <div className="flex flex-wrap items-center gap-3">
                <p className="text-xl font-bold text-slate-900">{reservation.vehicle.plate}</p>
                <Chip tone="danger">Severe</Chip>
                <Chip tone="neutral">{label(d.area)}</Chip>
              </div>
              <p className="mt-1 text-sm text-slate-600">{d.description}</p>
            </div>
          ))}
          {result.vehicleStatus === 'OUT_OF_SERVICE' && (
            <p className="mt-3 text-[15px] text-red-700">
              A severe damage was reported. The vehicle is out of service until the fleet manager changes its status.
            </p>
          )}
        </section>
      )}

      <div className="flex flex-wrap items-center gap-3 rounded-xl bg-white px-4 py-3 shadow-card">
        <span className="text-sm font-semibold text-navy">Vehicle status</span>
        <Chip tone={statusTone(result.vehicleStatus)}>{label(result.vehicleStatus)}</Chip>
      </div>

      <div>
        <Link to="/reservations" className={LINK_SECONDARY}>
          Back to my reservations
        </Link>
      </div>
    </div>
  );
}

/* ---------- Page ---------- */

type Done = { kind: 'pickup'; record: HandoverRecord } | { kind: 'return'; result: ReturnResult; damages: DamageForm[] };

/** US-42 · Screens S6, S7, S8, S8b (Figma): pickup and return checklists and the return result. */
export function HandoverPage({ mode }: { mode: HandoverMode }) {
  const [params, setParams] = useSearchParams();
  const reservationId = params.get('reservation');
  const [items, setItems] = useState<ChecklistTemplateItem[] | null>(null);
  const [reservation, setReservation] = useState<Reservation | null>(null);
  const [loadError, setLoadError] = useState<Message | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<Message | null>(null);
  const [done, setDone] = useState<Done | null>(null);

  useEffect(() => {
    let active = true;
    api
      .GET('/checklist-templates')
      .then(({ data, error: problem }) => {
        if (!active) return;
        if (!Array.isArray(data)) {
          setLoadError(problemMessage(problem, 'The checklist could not be loaded.'));
          return;
        }
        const template = data.find((t) => t.type === MODE[mode].template);
        if (template) setItems(template.items);
        else setLoadError({ title: 'Checklist not found', detail: `There is no ${mode} checklist template.` });
      })
      .catch(() => active && setLoadError(UNREACHABLE));
    return () => {
      active = false;
    };
  }, [mode]);

  useEffect(() => {
    setReservation(null);
    setDone(null);
    setError(null);
    if (!reservationId) return;
    let active = true;
    api
      .GET('/reservations/{reservationId}', { params: { path: { reservationId } } })
      .then(({ data, error: problem }) => {
        if (!active) return;
        if (data) setReservation(data);
        else setLoadError(problemMessage(problem, 'The reservation could not be loaded.'));
      })
      .catch(() => active && setLoadError(UNREACHABLE));
    return () => {
      active = false;
    };
  }, [reservationId]);

  async function submit(form: HandoverForm) {
    if (!reservation || !items) return;
    setSubmitting(true);
    setError(null);
    const body = {
      odometerKm: Number(form.odometerKm),
      fuelLevelPercent: Number(form.fuelLevelPercent),
      items: items.map((item) => ({ code: item.code, ok: form.checked.includes(item.code) })),
    };
    const path = { params: { path: { reservationId: reservation.id } } };
    try {
      if (mode === 'pickup') {
        const { data, error: problem } = await api.POST('/reservations/{reservationId}/pickup', { ...path, body });
        if (data) setDone({ kind: 'pickup', record: data });
        else setError(problemMessage(problem, 'The pickup could not be recorded.'));
      } else {
        const damages = form.damages.map((d) => ({
          area: d.area as DamageArea,
          severity: d.severity as DamageSeverity,
          description: d.description.trim(),
        }));
        const { data, error: problem } = await api.POST('/reservations/{reservationId}/return', { ...path, body: { ...body, damages } });
        if (data) setDone({ kind: 'return', result: data, damages: form.damages });
        else setError(problemMessage(problem, 'The return could not be recorded.'));
      }
    } catch {
      setError(UNREACHABLE);
    } finally {
      setSubmitting(false);
    }
  }

  const finished = done != null;
  const header =
    done?.kind === 'pickup'
      ? { title: 'Pickup recorded', subtitle: 'The trip has started. Fill in the return checklist when you bring the vehicle back.' }
      : done?.kind === 'return'
        ? { title: 'Return completed', subtitle: 'Result of the return, including any maintenance alert raised by the system.' }
        : TEXT[mode];
  const step = mode === 'pickup' ? (finished ? 4 : 3) : finished ? 5 : 4;
  const wrongStatus = reservation && !finished && reservation.status !== MODE[mode].status;

  return (
    <div className="mx-auto flex w-full max-w-[760px] flex-col gap-6">
      <PageHeader title={header.title} subtitle={header.subtitle} />
      <div>
        <Stepper steps={TRIP_STEPS} current={step} />
      </div>

      {loadError && (
        <div>
          <LoadError title={loadError.title} detail={loadError.detail} />
        </div>
      )}

      {!reservationId && !loadError && <ReservationPicker mode={mode} onPick={(id) => setParams({ reservation: id })} />}

      {reservationId && !loadError && (!reservation || !items) && (
        <p role="status" className="text-sm text-slate-600">
          Loading the checklist…
        </p>
      )}

      {wrongStatus && (
        <div>
          <Banner tone="warning" title={`This reservation is ${label(reservation.status).toLowerCase()}`}>
            {mode === 'pickup'
              ? 'Pickup is only possible for a confirmed reservation.'
              : 'Return is only possible after pickup, for an active reservation.'}
          </Banner>
        </div>
      )}

      {reservation && items && !done && !loadError && (
        <ChecklistForm key={reservation.id} mode={mode} reservation={reservation} items={items} submitting={submitting} error={error} onSubmit={submit} />
      )}

      {reservation && done?.kind === 'pickup' && <PickupDone reservation={reservation} record={done.record} />}
      {reservation && done?.kind === 'return' && <ReturnResultView reservation={reservation} result={done.result} damages={done.damages} />}
    </div>
  );
}
