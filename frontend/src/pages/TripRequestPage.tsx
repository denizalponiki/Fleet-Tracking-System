import { useEffect, useRef, useState, type FormEvent } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { api } from '../api/client';
import { problemMessage } from '../api/problem';
import { Banner } from '../components/Banner';
import { LoadError } from '../components/LoadError';
import { Button } from '../components/Button';
import { Chip } from '../components/Chip';
import { Icon } from '../components/Icon';
import { Input } from '../components/Input';
import { label, plainText } from '../components/labels';
import { NumberInput } from '../components/NumberInput';
import { PageHeader } from '../components/PageHeader';
import { Select } from '../components/Select';
import { statusTone } from '../components/status';
import { Stepper } from '../components/Stepper';
import {
  departureError,
  nextQuarter,
  EMPTY_TRIP,
  formatRange,
  locationLabel,
  suggestedKm,
  toOffsetIso,
  TRIP_STEPS,
  validateTrip,
  type Location,
  type RecommendationResult,
  type Reservation,
  type TripErrors,
  type TripForm,
} from './trip';

type Message = { title: string; detail: string };

/** The time pickers offer quarter hours (00, 15, 30, 45) instead of all 60 minutes. */
const TIME_STEP_SECONDS = 15 * 60;

const UNREACHABLE: Message = { title: 'Server not reachable', detail: 'Check your connection and try again.' };

type Step =
  | { name: 'form' }
  | { name: 'results'; result: RecommendationResult }
  | { name: 'confirmed'; reservation: Reservation };

/* ---------- S2 · Trip details ---------- */

function TripFormView({
  form,
  locations,
  locationsError,
  onChange,
  onSubmit,
  searching,
  error,
}: {
  form: TripForm;
  locations: Location[];
  locationsError: Message | null;
  onChange: (patch: Partial<TripForm>, field?: keyof TripForm) => void;
  onSubmit: () => void;
  searching: boolean;
  error: Message | null;
}) {
  const [errors, setErrors] = useState<TripErrors>({});
  const formRef = useRef<HTMLFormElement>(null);
  const distance = locations.find((l) => l.id === form.destinationId)?.distanceKmFromBase ?? 0;
  const short = Number(form.estimatedKm) > 0 && Number(form.estimatedKm) < distance * 2;

  function submit(event: FormEvent) {
    event.preventDefault();
    const found = validateTrip(form, distance);
    setErrors(found);
    if (Object.keys(found).length > 0) {
      requestAnimationFrame(() => formRef.current?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus());
      return;
    }
    onSubmit();
  }

  function field<K extends keyof TripForm>(name: K) {
    return (value: TripForm[K]) => {
      onChange({ [name]: value } as Partial<TripForm>, name);
      if (name in errors) setErrors((current) => ({ ...current, [name]: undefined }));
    };
  }

  return (
    <form ref={formRef} noValidate onSubmit={submit} className="rounded-2xl bg-white p-6 shadow-card">
      <h2 className="text-lg font-semibold text-slate-900">Trip details</h2>

      {locationsError && (
        <div className="mt-4">
          <LoadError title={locationsError.title} detail={locationsError.detail} />
        </div>
      )}

      <div className="mt-4 grid grid-cols-1 gap-x-4 gap-y-5 md:grid-cols-2">
        <Select
          className="md:col-span-2"
          label="Destination"
          helper="Choose a campus or site"
          error={errors.destinationId}
          value={form.destinationId}
          onChange={(e) => field('destinationId')(e.target.value)}
        >
          <option value="">Select a destination…</option>
          {locations.map((location) => (
            <option key={location.id} value={location.id}>
              {locationLabel(location)}
            </option>
          ))}
        </Select>
        <Input
          type="datetime-local"
          step={TIME_STEP_SECONDS}
          min={nextQuarter()}
          label="Start"
          helper="Date and time of departure"
          error={errors.startAt}
          value={form.startAt}
          onChange={(e) => field('startAt')(e.target.value)}
        />
        <Input
          type="datetime-local"
          step={TIME_STEP_SECONDS}
          min={form.startAt || undefined}
          label="End"
          helper="At most 14 days after the start"
          error={errors.endAt}
          value={form.endAt}
          onChange={(e) => field('endAt')(e.target.value)}
        />
        <NumberInput
          maxDigits={2}
          label="Seats needed"
          helper="Including the driver"
          error={errors.seats}
          value={form.seats}
          onChange={(e) => field('seats')(e.target.value)}
        />
        <NumberInput
          maxDigits={4}
          label="Estimated distance (km)"
          helper={short ? `Shorter than the round trip (${distance * 2} km)` : 'Round trip'}
          error={errors.estimatedKm}
          value={form.estimatedKm}
          onChange={(e) => field('estimatedKm')(e.target.value)}
        />
        <Input
          className="md:col-span-2"
          label="Purpose"
          helper="3–200 characters"
          maxLength={200}
          error={errors.purpose}
          value={form.purpose}
          onChange={(e) => field('purpose')(e.target.value)}
        />
        <label className="flex items-start gap-3 text-sm text-slate-700 md:col-span-2">
          <input
            type="checkbox"
            className="mt-0.5 h-4 w-4 accent-primary"
            checked={form.allowRideSharing}
            onChange={(e) => field('allowRideSharing')(e.target.checked)}
          />
          <span>
            <span className="font-semibold text-navy">Offer free seats for ride sharing</span>
            <span className="block text-xs text-slate-500">Colleagues going to the same destination can join this trip.</span>
          </span>
        </label>
      </div>

      {error && (
        <div className="mt-5">
          <Banner tone="danger" title={error.title}>
            {error.detail}
          </Banner>
        </div>
      )}

      <div className="mt-6 flex gap-3">
        <Button type="submit" loading={searching} disabled={locationsError != null}>
          Find suitable vehicles
        </Button>
      </div>
    </form>
  );
}

/* ---------- S3 · Recommendation ---------- */

function SummaryChip({ label, value }: { label: string; value: string }) {
  return (
    <span className="rounded-full border border-line bg-white px-4 py-1.5 text-[13px] text-slate-600">
      {label} <span className="ml-1 font-semibold text-slate-900">{value}</span>
    </span>
  );
}

function RecommendationView({
  form,
  destination,
  result,
  reservingId,
  error,
  onReserve,
  onEdit,
}: {
  form: TripForm;
  destination: Location | undefined;
  result: RecommendationResult;
  reservingId: string | null;
  error: Message | null;
  onReserve: (vehicleId: string) => void;
  onEdit: () => void;
}) {
  const { recommended, blocked } = result;
  return (
    <>
      <div className="flex flex-wrap items-center gap-2">
        {destination && <SummaryChip label="Destination" value={destination.name} />}
        <SummaryChip label="When" value={formatRange(form.startAt, form.endAt)} />
        <SummaryChip label="Seats" value={form.seats} />
        <SummaryChip label="Distance" value={`${form.estimatedKm} km`} />
        <button type="button" onClick={onEdit} className="ml-2 text-sm font-semibold text-primary underline-offset-2 hover:underline">
          Edit request
        </button>
      </div>

      {error && (
        <div className="max-w-[720px]">
          <Banner tone="danger" title={error.title}>
            {error.detail}
          </Banner>
        </div>
      )}

      <div className="grid grid-cols-1 items-start gap-6 xl:grid-cols-2">
        <section aria-labelledby="recommended-title" className="rounded-2xl bg-white p-6 shadow-card">
          <h2 id="recommended-title" className="text-lg font-semibold text-slate-900">
            Recommended ({recommended.length})
          </h2>
          {recommended.length === 0 ? (
            <p className="mt-4 text-sm text-slate-600">
              No vehicle fits this trip. Try other dates or fewer seats, or check the reasons on the right.
            </p>
          ) : (
            <ul className="mt-4 flex flex-col gap-4">
              {recommended.map(({ vehicle, score, warnings }) => (
                <li key={vehicle.id} data-testid="recommended" className="rounded-xl border border-green-200 bg-green-50 p-4">
                  <div className="flex flex-wrap items-center gap-3">
                    <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-white text-primary">
                      <Icon name="car" />
                    </span>
                    <h3 className="text-lg font-bold text-slate-900">{vehicle.plate}</h3>
                    <Chip tone="success">Recommended</Chip>
                    <span className="text-xs text-slate-500">score {score.toFixed(2)}</span>
                  </div>
                  <p className="mt-2 text-sm text-slate-600">
                    {label(vehicle.type)} · {vehicle.seatCount} seats · {vehicle.odometerKm.toLocaleString('en-US')} km · {label(vehicle.status)}
                  </p>
                  {warnings.map((warning) => (
                    <p key={warning.code} className="mt-2 flex flex-wrap items-center gap-2 text-[13px] text-amber-800">
                      <Chip tone="warning">{label(warning.code)}</Chip>
                      {warning.message}
                    </p>
                  ))}
                  <Button
                    className="mt-3"
                    loading={reservingId === vehicle.id}
                    disabled={reservingId != null && reservingId !== vehicle.id}
                    onClick={() => onReserve(vehicle.id)}
                  >
                    Reserve {vehicle.plate}
                  </Button>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section aria-labelledby="blocked-title" className="rounded-2xl bg-white p-6 shadow-card">
          <h2 id="blocked-title" className="text-lg font-semibold text-slate-900">
            Not available for this trip ({blocked.length})
          </h2>
          {blocked.length === 0 ? (
            <p className="mt-4 text-sm text-slate-600">Every vehicle fits this trip.</p>
          ) : (
            <ul className="mt-4 flex flex-col gap-4">
              {blocked.map(({ vehicle, reasons }) => (
                <li key={vehicle.id} data-testid="blocked" className="rounded-xl border border-red-200 bg-red-50 p-4">
                  <div className="flex flex-wrap items-center gap-3">
                    <span className="flex h-10 w-10 items-center justify-center rounded-lg bg-white text-primary">
                      <Icon name="car" />
                    </span>
                    <h3 className="text-lg font-bold text-slate-900">{vehicle.plate}</h3>
                    <Chip tone="danger">Blocked</Chip>
                  </div>
                  <p className="mt-2 text-sm text-slate-600">
                    {label(vehicle.type)} · {vehicle.seatCount} seats · {vehicle.odometerKm.toLocaleString('en-US')} km
                  </p>
                  {reasons.map((reason) => (
                    <div key={reason.code} className="mt-2 text-[13px] text-red-800">
                      <Chip tone="danger">{label(reason.code)}</Chip>
                      <p className="mt-1">{plainText(reason.message)}</p>
                    </div>
                  ))}
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </>
  );
}

/* ---------- S4 · Reservation confirmed ---------- */

function ConfirmedView({ reservation, onNewRequest }: { reservation: Reservation; onNewRequest: () => void }) {
  const r = reservation;
  const range = formatRange(r.startAt, r.endAt);
  return (
    <div className="flex flex-col gap-6">
      <Banner tone="success" title="Reservation confirmed">
        {r.vehicle.plate} is reserved for {range}. Status: {label(r.status).toLowerCase()}.
      </Banner>

      <section aria-labelledby="details-title" className="rounded-2xl bg-white p-6 shadow-card">
        <h2 id="details-title" className="text-lg font-semibold text-slate-900">
          Reservation details
        </h2>
        <div className="mt-3 flex flex-wrap items-center gap-3">
          <p className="text-xl font-bold text-slate-900">
            {r.vehicle.plate} · {label(r.vehicle.type)}
          </p>
          <Chip tone={statusTone(r.status)}>{label(r.status)}</Chip>
        </div>
        <dl className="mt-4 flex flex-col gap-2 text-[15px] text-slate-700">
          <div>
            <dt className="inline">Destination: </dt>
            <dd className="inline">{r.destination.name}</dd>
          </div>
          <div>
            <dt className="inline">Purpose: </dt>
            <dd className="inline">{r.purpose}</dd>
          </div>
          <div>
            <dt className="inline">When: </dt>
            <dd className="inline">
              {range} · estimated {r.estimatedKm} km
            </dd>
          </div>
          <div>
            <dt className="inline">Seats: </dt>
            <dd className="inline">
              {r.seatsNeeded} needed ·{' '}
              {r.allowRideSharing ? `${r.seatsAvailable} free seats offered for ride sharing` : 'ride sharing off'}
            </dd>
          </div>
        </dl>
        <div className="mt-5 flex flex-wrap gap-3">
          <Link
            to={`/handover/pickup?reservation=${r.id}`}
            className="inline-flex items-center justify-center rounded-[10px] bg-primary px-[18px] py-3 text-sm font-semibold text-white hover:bg-primary-dark"
          >
            Start pickup checklist
          </Link>
          <Button variant="secondary" onClick={onNewRequest}>
            New trip request
          </Button>
        </div>
      </section>

      {r.allowRideSharing && (
        <Banner title="Ride sharing">
          Colleagues travelling to {r.destination.name} at a similar time can see this trip under Ride matches and join it.
        </Banner>
      )}
    </div>
  );
}

/* ---------- Page ---------- */

const HEADERS = {
  form: { title: 'New trip request', subtitle: 'Tell the system where and when you are going; suitable vehicles are recommended for you.' },
  results: { title: 'Vehicle recommendation', subtitle: 'Suitable vehicles come first; unavailable vehicles are listed with the reason returned by the system.' },
  confirmed: { title: 'Reservation confirmed', subtitle: 'Review your trip and start the pickup checklist when you collect the vehicle.' },
} as const;

const STEP_INDEX = { form: 0, results: 1, confirmed: 2 } as const;

type StepName = Step['name'];

/** US-40 · Screens S2–S4 (Figma): trip request → recommendation → reservation confirmed. */
export function TripRequestPage() {
  const [result, setResult] = useState<Step>({ name: 'form' });
  const [form, setForm] = useState<TripForm>(EMPTY_TRIP);
  const [kmEdited, setKmEdited] = useState(false);
  const [locations, setLocations] = useState<Location[]>([]);
  const [locationsError, setLocationsError] = useState<Message | null>(null);
  const [searching, setSearching] = useState(false);
  const [reservingId, setReservingId] = useState<string | null>(null);
  const [error, setError] = useState<Message | null>(null);
  const navigate = useNavigate();
  const { state } = useLocation();

  // The recommendation has its own history entry, so the Back button of the browser returns to the filled-in form.
  const shownStep: StepName = (state as { step?: StepName } | null)?.step ?? 'form';
  const step: Step = result.name === shownStep ? result : { name: 'form' };

  function setStep(next: Step) {
    setResult(next);
    navigate('/trips/new', { state: next.name === 'form' ? null : { step: next.name }, replace: next.name === 'confirmed' });
  }

  useEffect(() => {
    let active = true;
    api
      .GET('/locations')
      .then(({ data, error: problem }) => {
        if (!active) return;
        if (Array.isArray(data)) setLocations(data);
        else setLocationsError(problemMessage(problem, 'The destinations could not be loaded.'));
      })
      .catch(() => active && setLocationsError(UNREACHABLE));
    return () => {
      active = false;
    };
  }, []);

  const destination = locations.find((l) => l.id === form.destinationId);

  function change(patch: Partial<TripForm>, field?: keyof TripForm) {
    if (field === 'estimatedKm') setKmEdited(true);
    setForm((current) => {
      const next = { ...current, ...patch };
      // Suggest the round trip when a destination is chosen, until the user types a distance.
      if (field === 'destinationId' && !kmEdited) {
        const chosen = locations.find((l) => l.id === next.destinationId);
        next.estimatedKm = chosen ? suggestedKm(chosen) : '';
      }
      return next;
    });
  }

  async function search() {
    setSearching(true);
    setError(null);
    try {
      const { data, error: problem } = await api.GET('/vehicles/recommendations', {
        params: {
          query: {
            startAt: toOffsetIso(form.startAt),
            endAt: toOffsetIso(form.endAt),
            seats: Number(form.seats),
            estimatedKm: Number(form.estimatedKm),
            destinationId: form.destinationId,
          },
        },
      });
      if (data) setStep({ name: 'results', result: data });
      else setError(problemMessage(problem, 'The recommendation could not be loaded.'));
    } catch {
      setError(UNREACHABLE);
    } finally {
      setSearching(false);
    }
  }

  async function reserve(vehicleId: string) {
    // The start can pass while the user compares the vehicles.
    if (departureError(form.startAt)) {
      setError({ title: 'The start time has passed', detail: 'Go back and choose a later start.' });
      return;
    }
    setReservingId(vehicleId);
    setError(null);
    try {
      const { data, error: problem } = await api.POST('/reservations', {
        body: {
          vehicleId,
          destinationId: form.destinationId,
          purpose: form.purpose.trim(),
          startAt: toOffsetIso(form.startAt),
          endAt: toOffsetIso(form.endAt),
          estimatedKm: Number(form.estimatedKm),
          seatsNeeded: Number(form.seats),
          allowRideSharing: form.allowRideSharing,
        },
      });
      if (data) {
        setStep({ name: 'confirmed', reservation: data });
        // Going back from here must not offer the same trip for a second reservation.
        setForm(EMPTY_TRIP);
        setKmEdited(false);
      }
      else setError(problemMessage(problem, 'The vehicle could not be reserved.'));
    } catch {
      setError(UNREACHABLE);
    } finally {
      setReservingId(null);
    }
  }

  function startOver() {
    setForm(EMPTY_TRIP);
    setKmEdited(false);
    setError(null);
    setStep({ name: 'form' });
  }

  const header = HEADERS[step.name];

  return (
    <div className={step.name === 'results' ? 'flex w-full flex-col gap-6' : 'mx-auto flex w-full max-w-[760px] flex-col gap-6'}>
      <PageHeader title={header.title} subtitle={header.subtitle} />
      <div>
        <Stepper steps={TRIP_STEPS} current={STEP_INDEX[step.name]} />
      </div>

      {step.name === 'form' && (
        <TripFormView
          form={form}
          locations={locations}
          locationsError={locationsError}
          onChange={change}
          onSubmit={search}
          searching={searching}
          error={error}
        />
      )}
      {step.name === 'results' && (
        <RecommendationView
          form={form}
          destination={destination}
          result={step.result}
          reservingId={reservingId}
          error={error}
          onReserve={reserve}
          onEdit={() => {
            setError(null);
            setStep({ name: 'form' });
          }}
        />
      )}
      {step.name === 'confirmed' && <ConfirmedView reservation={step.reservation} onNewRequest={startOver} />}
    </div>
  );
}
