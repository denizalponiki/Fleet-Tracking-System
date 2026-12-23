import { useCallback, useRef, useState, type FormEvent, type ReactNode } from 'react';
import { Link, useParams } from 'react-router-dom';
import { api } from '../api/client';
import { problemFieldErrors, problemMessage } from '../api/problem';
import { Banner } from '../components/Banner';
import { Button } from '../components/Button';
import { Chip } from '../components/Chip';
import { Input } from '../components/Input';
import { label } from '../components/labels';
import { NumberInput } from '../components/NumberInput';
import { PageHeader } from '../components/PageHeader';
import { Select } from '../components/Select';
import { statusTone } from '../components/status';
import { formatLitres } from './fuel';
import { Loaded } from './ReportParts';
import { LICENSE_CLASSES } from './users';
import { useLoad } from './useLoad';
import { DamageHistory, MaintenanceHistory } from './VehicleHistory';
import {
  formatKm,
  maintenanceDetail,
  MANUAL_STATUS,
  STATUS_HELP,
  validateVehicle,
  vehicleChanges,
  vehicleForm,
  vehicleSummary,
  type Vehicle,
  type VehicleErrors,
  type VehicleForm,
  type VehicleStatus,
} from './vehicles';

type Message = { title: string; detail: string };
const UNREACHABLE: Message = { title: 'Server not reachable', detail: 'Check your connection and try again.' };

type FormProps = { vehicle: Vehicle; onSaved: (vehicle: Vehicle, text: string) => void; onClose: () => void };

function useInvalidFocus() {
  const ref = useRef<HTMLFormElement>(null);
  return { ref, focus: () => requestAnimationFrame(() => ref.current?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus()) };
}

function FormFooter({ error, saving, submit, onClose }: { error: Message | null; saving: boolean; submit: string; onClose: () => void }) {
  return (
    <>
      {error && (
        <Banner tone="danger" title={error.title}>
          {error.detail}
        </Banner>
      )}
      <div className="flex flex-wrap gap-3">
        <Button type="submit" loading={saving}>
          {submit}
        </Button>
        <Button variant="secondary" disabled={saving} onClick={onClose}>
          Cancel
        </Button>
      </div>
    </>
  );
}

function EditDetails({ vehicle, onSaved, onClose }: FormProps) {
  const [form, setForm] = useState<VehicleForm>(() => vehicleForm(vehicle));
  const [errors, setErrors] = useState<VehicleErrors>({});
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<Message | null>(null);
  const invalid = useInvalidFocus();

  function update<K extends keyof VehicleForm>(key: K, value: VehicleForm[K]) {
    setForm((f) => ({ ...f, [key]: value }));
    setErrors((e) => ({ ...e, [key]: undefined }));
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    const found = validateVehicle(form, vehicle);
    setErrors(found);
    if (Object.keys(found).length > 0) {
      invalid.focus();
      return;
    }
    const body = vehicleChanges(form, vehicle);
    if (Object.keys(body).length === 0) {
      onClose();
      return;
    }
    setSaving(true);
    setError(null);
    try {
      const { data, error: problem } = await api.PATCH('/vehicles/{vehicleId}', { params: { path: { vehicleId: vehicle.id } }, body });
      if (data) {
        onSaved(data, 'The vehicle details were saved.');
        return;
      }
      setErrors(problemFieldErrors(problem));
      setError(problemMessage(problem, 'The details could not be saved.'));
    } catch {
      setError(UNREACHABLE);
    }
    setSaving(false);
  }

  return (
    <form ref={invalid.ref} noValidate onSubmit={submit} aria-label="Edit details" className="flex flex-col gap-5 border-t border-line pt-5">
      <div className="grid grid-cols-1 gap-x-4 gap-y-5 md:grid-cols-2 xl:grid-cols-3">
        <Input label="Brand and model" maxLength={80} error={errors.brandModel} value={form.brandModel} onChange={(e) => update('brandModel', e.target.value)} />
        <NumberInput label="Model year" maxDigits={4} error={errors.modelYear} value={form.modelYear} onChange={(e) => update('modelYear', e.target.value)} />
        <NumberInput label="Seats" maxDigits={2} helper="Including the driver" error={errors.seatCount} value={form.seatCount} onChange={(e) => update('seatCount', e.target.value)} />
        <NumberInput
          label="Tank capacity (L)"
          maxDigits={3}
          decimals={2}
          error={errors.tankCapacityLiters}
          value={form.tankCapacityLiters}
          onChange={(e) => update('tankCapacityLiters', e.target.value)}
        />
        <Select
          label="Required licence class"
          error={errors.requiredLicenseClass}
          value={form.requiredLicenseClass}
          onChange={(e) => update('requiredLicenseClass', e.target.value as VehicleForm['requiredLicenseClass'])}
        >
          {LICENSE_CLASSES.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </Select>
      </div>
      <FormFooter error={error} saving={saving} submit="Save details" onClose={onClose} />
    </form>
  );
}

function ChangeStatus({ vehicle, onSaved, onClose }: FormProps) {
  const options = MANUAL_STATUS[vehicle.status];
  const [status, setStatus] = useState<VehicleStatus | ''>(options.length === 1 ? options[0]! : '');
  const [reason, setReason] = useState('');
  const [errors, setErrors] = useState<{ status?: string; reason?: string }>({});
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<Message | null>(null);
  const invalid = useInvalidFocus();

  async function submit(event: FormEvent) {
    event.preventDefault();
    const text = reason.trim();
    const found = {
      ...(status ? {} : { status: 'Choose the new status.' }),
      ...(text.length >= 3 && text.length <= 300 ? {} : { reason: 'Write the reason in 3–300 characters.' }),
    };
    setErrors(found);
    if (Object.keys(found).length > 0 || !status) {
      invalid.focus();
      return;
    }
    setSaving(true);
    setError(null);
    try {
      const { data, error: problem } = await api.POST('/vehicles/{vehicleId}/status', { params: { path: { vehicleId: vehicle.id } }, body: { status, reason: text } });
      if (data) {
        onSaved(data, `The vehicle is now ${label(data.status).toLowerCase()}.`);
        return;
      }
      setErrors(problemFieldErrors(problem));
      setError(problemMessage(problem, 'The status could not be changed.'));
    } catch {
      setError(UNREACHABLE);
    }
    setSaving(false);
  }

  return (
    <form ref={invalid.ref} noValidate onSubmit={submit} aria-label="Change status" className="flex flex-col gap-5 border-t border-line pt-5">
      <div className="grid grid-cols-1 gap-x-4 gap-y-5 md:grid-cols-2">
        <Select
          label="New status"
          error={errors.status}
          helper={status ? (STATUS_HELP[status] ?? undefined) : undefined}
          value={status}
          onChange={(e) => {
            setStatus(e.target.value as VehicleStatus | '');
            setErrors((all) => ({ ...all, status: undefined }));
          }}
        >
          {options.length > 1 && <option value="">Select…</option>}
          {options.map((s) => (
            <option key={s} value={s}>
              {label(s)}
            </option>
          ))}
        </Select>
        <Input
          label="Reason"
          helper="3–300 characters"
          maxLength={300}
          error={errors.reason}
          value={reason}
          onChange={(e) => {
            setReason(e.target.value);
            setErrors((all) => ({ ...all, reason: undefined }));
          }}
        />
      </div>
      <FormFooter error={error} saving={saving} submit="Save status" onClose={onClose} />
    </form>
  );
}

function Fact({ name, children }: { name: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-xs text-slate-500">{name}</dt>
      <dd className="font-medium text-slate-900 [overflow-wrap:anywhere]">{children}</dd>
    </div>
  );
}

function Details({ initial }: { initial: Vehicle }) {
  const [vehicle, setVehicle] = useState(initial);
  const [form, setForm] = useState<'edit' | 'status' | null>(null);
  const [saved, setSaved] = useState<string | null>(null);
  const help = STATUS_HELP[vehicle.status];

  function open(next: 'edit' | 'status') {
    setSaved(null);
    setForm(next);
  }
  const props: FormProps = {
    vehicle,
    onClose: () => setForm(null),
    onSaved: (next, text) => {
      setVehicle(next);
      setSaved(text);
      setForm(null);
    },
  };

  return (
    <>
      {saved && <Banner tone="success" title={saved} />}

      <section aria-labelledby="vehicle-title" className="flex flex-col gap-5 rounded-2xl bg-white p-6 shadow-card">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
          <h2 id="vehicle-title" className="text-2xl font-bold text-navy">
            {vehicle.plate}
          </h2>
          <Chip tone={statusTone(vehicle.status)}>{label(vehicle.status)}</Chip>
          <p className="text-sm text-slate-600">{vehicleSummary(vehicle)}</p>
        </div>
        {help && <p className="text-sm text-slate-600">{help}</p>}
        <dl className="grid grid-cols-2 gap-x-6 gap-y-4 text-[15px] md:grid-cols-3">
          <Fact name="Brand and model">{vehicle.brandModel || '—'}</Fact>
          <Fact name="Model year">{vehicle.modelYear ?? '—'}</Fact>
          <Fact name="Odometer">{formatKm(vehicle.odometerKm)}</Fact>
          <Fact name="Tank capacity">{formatLitres(vehicle.tankCapacityLiters)}</Fact>
          <Fact name="Required licence class">{vehicle.requiredLicenseClass}</Fact>
          <Fact name={`Maintenance: ${label(vehicle.maintenance.overallStatus)}`}>{maintenanceDetail(vehicle.maintenance)}</Fact>
        </dl>

        {form === null && (
          <div className="flex flex-wrap gap-3">
            <Button variant="secondary" onClick={() => open('edit')}>
              Edit details
            </Button>
            {MANUAL_STATUS[vehicle.status].length > 0 && (
              <Button variant="secondary" onClick={() => open('status')}>
                Change status
              </Button>
            )}
          </div>
        )}
        {form === 'edit' && <EditDetails {...props} />}
        {form === 'status' && <ChangeStatus {...props} />}
      </section>

      <div className="grid grid-cols-1 items-start gap-6 xl:grid-cols-2">
        <MaintenanceHistory vehicleId={vehicle.id} plate={vehicle.plate} />
        <DamageHistory vehicleId={vehicle.id} plate={vehicle.plate} />
      </div>
    </>
  );
}

/** US-09, US-17 and US-28: one vehicle with its details, status, services and damage. Opened from the vehicle cards. */
export function VehicleDetailPage() {
  const { vehicleId = '' } = useParams();
  const request = useCallback(() => api.GET('/vehicles/{vehicleId}', { params: { path: { vehicleId } } }), [vehicleId]);
  const load = useLoad(request, 'The vehicle could not be loaded.');
  return (
    <>
      <div className="flex flex-col gap-3">
        <Link to="/vehicles" className="w-fit text-sm font-semibold text-primary underline-offset-2 hover:underline">
          ← All vehicles
        </Link>
        <PageHeader title="Vehicle details" subtitle="Details, status, service history and reported damage of one vehicle." />
      </div>
      <Loaded load={load} what="the vehicle">
        {(vehicle) => <Details key={vehicle.id} initial={vehicle} />}
      </Loaded>
    </>
  );
}
