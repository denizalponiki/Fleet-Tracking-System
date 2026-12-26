import { useEffect, useRef, useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { api, type Schemas } from '../api/client';
import { problemMessage } from '../api/problem';
import { useAuth } from '../auth/useAuth';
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
import { validateSearch, type Search, type SearchErrors } from './rides';
import { nextQuarter, formatRange, locationLabel, toOffsetIso, type Location } from './trip';

type RideMatch = Schemas['RideMatch'];
type Message = { title: string; detail: string };

const UNREACHABLE: Message = { title: 'Server not reachable', detail: 'Check your connection and try again.' };
const TOLERANCES = ['15', '30', '60', '120'];

/** US-41 · Screen S5 (Figma): find rides to the same destination at a similar time and join one. */
export function RideMatchesPage() {
  const { user } = useAuth();
  const [locations, setLocations] = useState<Location[]>([]);
  const [loadError, setLoadError] = useState<Message | null>(null);
  const [search, setSearch] = useState<Search>({ destinationId: '', departAt: '', seats: '1', toleranceMinutes: '30' });
  const [errors, setErrors] = useState<SearchErrors>({});
  const [matches, setMatches] = useState<RideMatch[] | null>(null);
  const [searching, setSearching] = useState(false);
  const [joiningId, setJoiningId] = useState<string | null>(null);
  const [joined, setJoined] = useState<string[]>([]);
  const [result, setResult] = useState<{ tone: 'success' | 'danger'; message: Message } | null>(null);
  const formRef = useRef<HTMLFormElement>(null);

  useEffect(() => {
    let active = true;
    api
      .GET('/locations')
      .then(({ data, error }) => {
        if (!active) return;
        if (Array.isArray(data)) setLocations(data);
        else setLoadError(problemMessage(error, 'The destinations could not be loaded.'));
      })
      .catch(() => active && setLoadError(UNREACHABLE));
    return () => {
      active = false;
    };
  }, []);

  function update<K extends keyof Search>(key: K, value: Search[K]) {
    setSearch((s) => ({ ...s, [key]: value }));
    setErrors((e) => ({ ...e, [key]: undefined }));
  }

  async function find(event: FormEvent) {
    event.preventDefault();
    const found = validateSearch(search);
    setErrors(found);
    if (Object.keys(found).length > 0) {
      requestAnimationFrame(() => formRef.current?.querySelector<HTMLElement>('[aria-invalid="true"]')?.focus());
      return;
    }
    setSearching(true);
    setResult(null);
    try {
      const { data, error } = await api.GET('/rides/matches', {
        params: {
          query: {
            destinationId: search.destinationId,
            departAt: toOffsetIso(search.departAt),
            seats: Number(search.seats),
            toleranceMinutes: Number(search.toleranceMinutes),
          },
        },
      });
      if (Array.isArray(data)) setMatches(data);
      else {
        setMatches(null);
        setResult({ tone: 'danger', message: problemMessage(error, 'The rides could not be loaded.') });
      }
    } catch {
      setResult({ tone: 'danger', message: UNREACHABLE });
    } finally {
      setSearching(false);
    }
  }

  async function join(ride: RideMatch) {
    setJoiningId(ride.reservationId);
    setResult(null);
    try {
      const { data, error } = await api.POST('/reservations/{reservationId}/passengers', {
        params: { path: { reservationId: ride.reservationId } },
      });
      if (data) {
        setJoined((list) => [...list, ride.reservationId]);
        setResult({
          tone: 'success',
          message: {
            title: 'You joined the ride',
            detail: `You are a passenger on ${data.vehicle.plate} to ${data.destination.name}. The trip appears under My reservations.`,
          },
        });
      } else {
        // 409 ALREADY_JOINED / closed to sharing, 422 SEAT_CAPACITY_EXCEEDED: the server says why.
        const problem = problemMessage(error, 'There are no free seats left, or you have already joined this ride.');
        setResult({ tone: 'danger', message: { title: `Could not join this ride: ${problem.title}`, detail: problem.detail } });
      }
    } catch {
      setResult({ tone: 'danger', message: UNREACHABLE });
    } finally {
      setJoiningId(null);
    }
  }

  return (
    <div className="mx-auto flex w-full max-w-[960px] flex-col gap-6">
      <PageHeader title="Ride matches" subtitle="Join a colleague's trip to the same destination at a similar time and share the ride." />

      {loadError && (
        <LoadError title={loadError.title} detail={loadError.detail} />
      )}

      <form ref={formRef} noValidate onSubmit={find} className="rounded-2xl bg-white p-6 shadow-card">
        <h2 className="text-lg font-semibold text-navy">Find a ride</h2>
        <div className="mt-4 grid grid-cols-1 gap-x-4 gap-y-5 md:grid-cols-2 xl:grid-cols-[minmax(0,2fr)_minmax(0,2fr)_minmax(0,1fr)_minmax(0,1fr)]">
          <Select label="Destination" error={errors.destinationId} value={search.destinationId} onChange={(e) => update('destinationId', e.target.value)}>
            <option value="">Select a destination…</option>
            {locations.map((l) => (
              <option key={l.id} value={l.id}>
                {locationLabel(l)}
              </option>
            ))}
          </Select>
          <Input type="datetime-local" step={900} min={nextQuarter()} label="Departure" error={errors.departAt} value={search.departAt} onChange={(e) => update('departAt', e.target.value)} />
          <NumberInput maxDigits={2} label="Seats" error={errors.seats} value={search.seats} onChange={(e) => update('seats', e.target.value)} />
          <Select label="Within" value={search.toleranceMinutes} onChange={(e) => update('toleranceMinutes', e.target.value)}>
            {TOLERANCES.map((t) => (
              <option key={t} value={t}>
                ± {t} min
              </option>
            ))}
          </Select>
        </div>
        <div className="mt-5">
          <Button type="submit" loading={searching} disabled={loadError != null}>
            Find rides
          </Button>
        </div>
      </form>

      {matches && (
        <section aria-labelledby="matches-title" className="rounded-2xl bg-white p-6 shadow-card">
          <h2 id="matches-title" className="text-lg font-semibold text-navy">
            Matching rides ({matches.length})
          </h2>
          {matches.length === 0 ? (
            <p className="mt-3 text-sm text-slate-600">No ride matches this destination and time. Try a wider time window, or make your own trip request.</p>
          ) : (
            <ul className="mt-4 flex flex-col gap-3">
              {matches.map((ride) => {
                const isJoined = joined.includes(ride.reservationId);
                return (
                  <li key={ride.reservationId} data-testid="ride" className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-line bg-field p-4">
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-3">
                        <h3 className="text-lg font-semibold text-slate-900">{ride.destination.name}</h3>
                        <Chip tone="success">{ride.seatsAvailable === 1 ? '1 seat available' : `${ride.seatsAvailable} seats available`}</Chip>
                      </div>
                      <p className="mt-1 text-sm text-slate-700">
                        Driver: {ride.driver.fullName} · <Plate size="xs">{ride.vehicle.plate}</Plate> · {label(ride.vehicle.type)}
                      </p>
                      <p className="text-sm text-slate-600">
                        {formatRange(ride.startAt, ride.endAt)} · departure difference: {ride.departureDiffMinutes} min
                      </p>
                    </div>
                    {ride.driver.id === user?.id ? (
                      <Chip tone="neutral">Your trip</Chip>
                    ) : isJoined ? (
                      <Chip tone="info">Joined</Chip>
                    ) : (
                      <Button loading={joiningId === ride.reservationId} disabled={joiningId != null && joiningId !== ride.reservationId} onClick={() => join(ride)}>
                        Join this ride<span className="sr-only"> with {ride.driver.fullName}</span>
                      </Button>
                    )}
                  </li>
                );
              })}
            </ul>
          )}
        </section>
      )}

      {result && (
        <Banner tone={result.tone} title={result.message.title}>
          {result.message.detail}
          {result.tone === 'success' && (
            <>
              {' '}
              <Link to="/reservations" className="font-semibold underline">
                Open My reservations
              </Link>
            </>
          )}
        </Banner>
      )}
    </div>
  );
}
