import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api, type Schemas } from '../api/client';
import { problemMessage } from '../api/problem';
import { useAuth } from '../auth/useAuth';
import { Banner } from '../components/Banner';
import { LoadError } from '../components/LoadError';
import { Chip } from '../components/Chip';
import { label } from '../components/labels';
import { PageHeader } from '../components/PageHeader';
import { statusTone } from '../components/status';
import { Plate } from '../components/Plate';
import { CancelReservation, LeaveRide } from './ReservationActions';
import { formatRange } from './trip';

type Reservation = Schemas['Reservation'];
type Status = Schemas['ReservationStatus'];
type Load = { state: 'loading' } | { state: 'error'; title: string; detail: string } | { state: 'done'; list: Reservation[]; total: number };

const TABS: { label: string; status: Status | null }[] = [
  { label: 'All', status: null },
  { label: 'Confirmed', status: 'CONFIRMED' },
  { label: 'Active', status: 'ACTIVE' },
  { label: 'Completed', status: 'COMPLETED' },
  { label: 'Cancelled', status: 'CANCELLED' },
];

const ACTION =
  'inline-flex whitespace-nowrap rounded-[10px] bg-primary px-4 py-2.5 text-sm font-semibold text-white hover:bg-primary-dark';

/** US-21 screen for the demo: STAFF see their own and joined trips, the fleet manager sees all (listReservations). */
export function ReservationsPage() {
  const { user } = useAuth();
  const manager = user?.role === 'FLEET_MANAGER';
  const [load, setLoad] = useState<Load>({ state: 'loading' });
  const [filter, setFilter] = useState<Status | null>(null);
  const [done, setDone] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    api
      .GET('/reservations', { params: { query: { size: 100 } } })
      .then(({ data, error }) => {
        if (!active) return;
        if (data) setLoad({ state: 'done', list: data.content, total: data.page.totalElements });
        else setLoad({ state: 'error', ...problemMessage(error, 'The reservations could not be loaded.') });
      })
      .catch(() => active && setLoad({ state: 'error', title: 'Server not reachable', detail: 'Check your connection and try again.' }));
    return () => {
      active = false;
    };
  }, []);

  /** Puts the answer of the server in the list; `null` takes the trip out of it (the user left the ride). */
  function change(id: string, next: Reservation | null, message: string) {
    setLoad((current) =>
      current.state === 'done'
        ? { ...current, list: current.list.flatMap((r) => (r.id !== id ? [r] : next ? [next] : [])), total: current.total - (next ? 0 : 1) }
        : current,
    );
    setDone(message);
  }

  const list = load.state === 'done' ? load.list : [];
  const shown = filter ? list.filter((r) => r.status === filter) : list;

  return (
    <div className="flex w-full flex-col gap-6">
      <PageHeader
        title={manager ? 'Reservations' : 'My reservations'}
        subtitle={manager ? 'Every reservation in the fleet.' : 'Your trips and the rides you joined. Start the pickup or return checklist from here.'}
      />

      {load.state === 'loading' && (
        <p role="status" className="text-sm text-slate-600">
          Loading reservations…
        </p>
      )}
      {load.state === 'error' && (
        <div className="max-w-[720px]">
          <LoadError title={load.title} detail={load.detail} />
        </div>
      )}

      {done && (
        <Banner tone="success" title={done} />
      )}

      {load.state === 'done' && (
        <>
          <div role="group" aria-label="Filter by status" className="flex w-fit max-w-full flex-wrap gap-1 rounded-xl bg-tint-100 p-1">
            {TABS.map((tab) => {
              const count = tab.status ? list.filter((r) => r.status === tab.status).length : list.length;
              return (
                <button
                  key={tab.label}
                  type="button"
                  aria-pressed={filter === tab.status}
                  onClick={() => setFilter(tab.status)}
                  className={`rounded-lg px-4 py-2 text-sm ${filter === tab.status ? 'bg-white font-semibold text-navy shadow-sm' : 'text-slate-700 hover:bg-white/60'}`}
                >
                  {tab.label} ({count})
                </button>
              );
            })}
          </div>

          {shown.length === 0 ? (
            <div className="flex flex-col items-start gap-4 rounded-2xl bg-white p-6 shadow-card">
              <p className="text-[15px] text-slate-700">{list.length === 0 ? 'No reservations yet.' : 'No reservations with this status.'}</p>
              {!manager && list.length === 0 && (
                <Link to="/trips/new" className={ACTION}>
                  New trip request
                </Link>
              )}
            </div>
          ) : (
            <ul className="flex flex-col gap-3">
              {shown.map((r) => {
                const passenger = !manager && user != null && r.requester.id !== user.id;
                return (
                  <li key={r.id} data-testid="reservation" className="flex flex-wrap items-center justify-between gap-4 rounded-2xl bg-white p-5 shadow-card">
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-3">
                        <h2 className="flex flex-wrap items-center gap-2.5 text-lg font-bold text-navy">
                          <Plate>{r.vehicle.plate}</Plate> {r.destination.name}
                        </h2>
                        <Chip tone={statusTone(r.status)}>{label(r.status)}</Chip>
                        {passenger && <Chip tone="info">Passenger</Chip>}
                      </div>
                      <p className="mt-1 text-sm text-slate-700">
                        {formatRange(r.startAt, r.endAt)} · {r.purpose}
                      </p>
                      <p className="text-sm text-slate-600">
                        {manager || passenger ? `Driver: ${r.requester.fullName} · ` : ''}
                        {r.passengers.length === 1 ? '1 passenger' : `${r.passengers.length} passengers`}
                        {r.status === 'CONFIRMED' && (r.allowRideSharing ? ` · ${r.seatsAvailable} free ${r.seatsAvailable === 1 ? 'seat' : 'seats'} for ride sharing` : ' · ride sharing off')}
                      </p>
                      {r.status === 'CANCELLED' && r.cancelReason && <p className="text-sm text-slate-600">Cancelled: {r.cancelReason}</p>}
                    </div>
                    {!manager && !passenger && r.status === 'CONFIRMED' && (
                      <Link to={`/handover/pickup?reservation=${r.id}`} className={ACTION}>
                        Start pickup<span className="sr-only"> for {r.vehicle.plate}</span>
                      </Link>
                    )}
                    {!manager && !passenger && r.status === 'ACTIVE' && (
                      <Link to={`/handover/return?reservation=${r.id}`} className={ACTION}>
                        Start return<span className="sr-only"> for {r.vehicle.plate}</span>
                      </Link>
                    )}
                    {r.status === 'CONFIRMED' && (
                      <div className="flex w-full border-t border-line/60 pt-3">
                        {passenger ? (
                          <LeaveRide reservation={r} userId={user.id} onLeft={() => change(r.id, null, `You left the ride to ${r.destination.name}.`)} />
                        ) : (
                          <CancelReservation reservation={r} onCancelled={(next) => change(r.id, next, `The reservation of ${r.vehicle.plate} is cancelled.`)} />
                        )}
                      </div>
                    )}
                  </li>
                );
              })}
            </ul>
          )}
          {load.total > list.length && <p className="text-sm text-slate-600">Showing the first {list.length} of {load.total} reservations.</p>}
        </>
      )}
    </div>
  );
}
