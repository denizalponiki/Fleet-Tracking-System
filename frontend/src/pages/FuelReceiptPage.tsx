import { useEffect, useRef, useState, type FormEvent } from 'react';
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
import { Plate } from '../components/Plate';
import { toOffsetIso } from './trip';
import {
  anomalyText,
  formatLitres,
  formatTry,
  nowLocal,
  toNumber,
  validateFuel,
  vehicleOption,
  type FuelErrors,
  type FuelForm,
  type FuelReceipt,
} from './fuel';
import { decimal } from './reports';
import { odometerDoubt, priceDoubt, unitPrice, useSecondLook } from './secondLook';
import { FuelHistory } from './FuelHistory';
import { formatDateTime, km } from './maintenance';
import type { Vehicle } from './vehicles';

type Message = { title: string; detail: string };
const UNREACHABLE: Message = { title: 'Server not reachable', detail: 'Check your connection and try again.' };

const empty = (): FuelForm => ({ vehicleId: '', liters: '', totalPrice: '', odometerKm: '', fullTank: true, station: '', filledAt: nowLocal() });

/** US-44 · Screen S9 (Figma): record a fuel receipt and see the history of the chosen vehicle; the server computes the unit price. */
export function FuelReceiptPage() {
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [loadError, setLoadError] = useState<Message | null>(null);
  const [form, setForm] = useState<FuelForm>(empty);
  const [errors, setErrors] = useState<FuelErrors>({});
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<Message | null>(null);
  const [saved, setSaved] = useState<FuelReceipt | null>(null);
  const formRef = useRef<HTMLFormElement>(null);

  useEffect(() => {
    let active = true;
    api
      .GET('/vehicles', { params: { query: { size: 100 } } })
      .then(({ data, error: problem }) => {
        if (!active) return;
        if (data) setVehicles(data.content);
        else setLoadError(problemMessage(problem, 'The vehicles could not be loaded.'));
      })
      .catch(() => active && setLoadError(UNREACHABLE));
    return () => {
      active = false;
    };
  }, []);

  const vehicle = vehicles.find((v) => v.id === form.vehicleId);
  const price = unitPrice(form.liters, form.totalPrice);
  const secondLook = useSecondLook([odometerDoubt(form.odometerKm, vehicle?.odometerKm), priceDoubt(form.liters, form.totalPrice)]);

  function update<K extends keyof FuelForm>(key: K, value: FuelForm[K]) {
    setForm((f) => ({ ...f, [key]: value }));
    setErrors((e) => ({ ...e, [key]: undefined }));
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    const found = validateFuel(form, nowLocal());
    setErrors(found);
    if (Object.keys(found).length > 0) {
      requestAnimationFrame(() => formRef.current?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus());
      return;
    }
    if (secondLook.holdBack()) return;
    setSaving(true);
    setError(null);
    try {
      const { data, error: problem } = await api.POST('/fuel-receipts', {
        body: {
          vehicleId: form.vehicleId,
          liters: toNumber(form.liters),
          totalPrice: toNumber(form.totalPrice),
          odometerKm: Number(form.odometerKm),
          fullTank: form.fullTank,
          ...(form.station.trim() ? { station: form.station.trim() } : {}),
          filledAt: toOffsetIso(form.filledAt),
        },
      });
      if (data) setSaved(data);
      else setError(problemMessage(problem, 'The receipt could not be saved.'));
    } catch {
      setError(UNREACHABLE);
    } finally {
      setSaving(false);
    }
  }

  if (saved) {
    const plate = (vehicles.find((v) => v.id === saved.vehicleId) ?? vehicle)?.plate ?? '';
    return (
      <div className="mx-auto flex w-full max-w-[760px] flex-col gap-6">
        <PageHeader title="Fuel receipt saved" subtitle="The unit price is calculated by the system from the litres and the total amount." />
        <div className="flex flex-col gap-6">
          <Banner tone="success" title="Fuel receipt saved">
            {plate}: {formatLitres(saved.liters)} for {formatTry(saved.totalPrice)}.
          </Banner>

          <section aria-labelledby="receipt-title" className="rounded-2xl bg-white p-6 shadow-card">
            <h2 id="receipt-title" className="text-lg font-semibold text-navy">
              Receipt summary
            </h2>
            <dl className="mt-4 grid grid-cols-1 gap-x-6 gap-y-3 text-[15px] sm:grid-cols-2">
              <div>
                <dt className="text-xs text-slate-500">Unit price</dt>
                <dd className="text-2xl font-bold text-navy">{formatTry(saved.unitPrice)} / L</dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Vehicle</dt>
                <dd className="mt-1">
                  <Plate>{plate}</Plate>
                </dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Litres · total</dt>
                <dd className="text-slate-800">
                  {formatLitres(saved.liters)} · {formatTry(saved.totalPrice)}
                </dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Odometer</dt>
                <dd className="text-slate-800">{km(saved.odometerKm)}</dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Filled at</dt>
                <dd className="text-slate-800">
                  {formatDateTime(saved.filledAt)}
                  {saved.station ? ` · ${saved.station}` : ''}
                </dd>
              </div>
              <div>
                <dt className="text-xs text-slate-500">Full tank</dt>
                <dd className="text-slate-800">{saved.fullTank ? 'Yes' : 'No'}</dd>
              </div>
            </dl>
          </section>

          {saved.anomaly && (
            <Banner tone="warning" title={saved.anomaly.type === 'CONSUMPTION_SPIKE' ? 'Consumption spike detected' : 'Receipt outside a reservation'}>
              <span className="mr-2 inline-block align-middle">
                <Chip tone="warning">{label(saved.anomaly.type)}</Chip>
              </span>
              {anomalyText(saved.anomaly)}
            </Banner>
          )}

          <FuelHistory vehicleId={saved.vehicleId} plate={plate} />

          <div>
            <Button
              variant="secondary"
              onClick={() => {
                setSaved(null);
                setForm(empty());
              }}
            >
              Record another receipt
            </Button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <>
      <PageHeader title="Fuel receipts" subtitle="Record a fuel receipt for your trip and see the vehicle's receipt history." />

      {loadError && (
        <LoadError title={loadError.title} detail={loadError.detail} />
      )}

      <div className="grid grid-cols-1 items-start gap-6 xl:grid-cols-[420px_minmax(0,1fr)]">
        <form ref={formRef} noValidate onSubmit={submit} className="rounded-2xl bg-white p-6 shadow-card">
          <h2 className="text-lg font-semibold text-navy">New fuel receipt</h2>
          <div className="mt-4 grid grid-cols-1 gap-x-4 gap-y-5 md:grid-cols-2">
            <Select className="md:col-span-2" label="Vehicle" error={errors.vehicleId} value={form.vehicleId} onChange={(e) => update('vehicleId', e.target.value)}>
              <option value="">Select a vehicle…</option>
              {vehicles.map((v) => (
                <option key={v.id} value={v.id}>
                  {vehicleOption(v)}
                </option>
              ))}
            </Select>
            <NumberInput
              decimals={2}
              maxDigits={4}
              label="Litres"
              helper={vehicle ? `Tank capacity: ${formatLitres(vehicle.tankCapacityLiters)}` : undefined}
              error={errors.liters}
              value={form.liters}
              onChange={(e) => update('liters', e.target.value)}
            />
            <NumberInput
              decimals={2}
              label="Total amount (TRY)"
              helper={price === null ? undefined : `${decimal(price)} TRY per litre`}
              error={errors.totalPrice}
              value={form.totalPrice}
              onChange={(e) => update('totalPrice', e.target.value)}
            />
            <NumberInput
              label="Odometer (km)"
              helper={vehicle ? `Vehicle mileage: ${km(vehicle.odometerKm)}` : undefined}
              error={errors.odometerKm}
              value={form.odometerKm}
              onChange={(e) => update('odometerKm', e.target.value)}
            />
            <Input
              type="datetime-local"
              step={60}
              label="Date and time"
              max={nowLocal()}
              error={errors.filledAt}
              value={form.filledAt}
              onChange={(e) => update('filledAt', e.target.value)}
            />
            <Input
              className="md:col-span-2"
              label="Station (optional)"
              maxLength={120}
              error={errors.station}
              value={form.station}
              onChange={(e) => update('station', e.target.value)}
            />
            <label className="flex items-center gap-3 text-sm text-slate-700 md:col-span-2">
              <input type="checkbox" className="h-4 w-4 accent-primary" checked={form.fullTank} onChange={(e) => update('fullTank', e.target.checked)} />
              <span>
                <span className="font-semibold text-navy">Tank filled up</span>
                <span className="block text-xs text-slate-500">Consumption (L/100 km) is calculated between two full-tank receipts.</span>
              </span>
            </label>
          </div>

          {secondLook.notice}

          {error && (
            <div className="mt-5">
              <Banner tone="danger" title={error.title}>
                {error.detail}
              </Banner>
            </div>
          )}

          <div className="mt-6">
            <Button type="submit" loading={saving} disabled={loadError != null}>
              Save receipt
            </Button>
          </div>
        </form>
        {vehicle ? (
          <FuelHistory key={vehicle.id} vehicleId={vehicle.id} plate={vehicle.plate} />
        ) : (
          <section aria-labelledby="history-title" className="rounded-2xl bg-white p-6 shadow-card">
            <h2 id="history-title" className="text-lg font-semibold text-navy">
              History
            </h2>
            <p className="mt-2 text-sm text-slate-600">Choose a vehicle to see its fuel receipts.</p>
          </section>
        )}
      </div>
    </>
  );
}
