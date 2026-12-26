import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { ROUTER_FUTURE } from '../App';
import { AuthContext, type AuthState } from '../auth/useAuth';
import { sentence } from '../test/sentence';
import { ReservationsPage } from './ReservationsPage';
import { RideMatchesPage } from './RideMatchesPage';
import { validateSearch } from './rides';

const KONYA = { id: '9c2b0000-0000-4000-8000-00000000c042', name: 'Konya Campus', city: 'Konya', distanceKmFromBase: 200 };
const VEHICLE = { id: 'v102', plate: '06 FS 102', type: 'MINIBUS', seatCount: 9, odometerKm: 59450, status: 'AVAILABLE' };
const ELIF = { id: 'u1', fullName: 'Elif Demir' };
const ME = { id: 'u2', email: 'colleague@campus.edu.tr', fullName: 'Colleague', role: 'STAFF' } as const;

const RIDE = {
  reservationId: 'r1',
  vehicle: VEHICLE,
  driver: ELIF,
  destination: KONYA,
  startAt: '2026-11-12T08:00:00+03:00',
  endAt: '2026-11-13T19:00:00+03:00',
  seatsAvailable: 2,
  departureDiffMinutes: 0,
};

const RESERVATION = {
  id: 'r1',
  vehicle: VEHICLE,
  requester: ELIF,
  destination: KONYA,
  purpose: 'Laboratory visit',
  startAt: RIDE.startAt,
  endAt: RIDE.endAt,
  estimatedKm: 400,
  seatsNeeded: 7,
  seatsAvailable: 1,
  allowRideSharing: true,
  status: 'CONFIRMED',
  passengers: [{ userId: 'u2', fullName: 'Colleague', joinedAt: '2026-11-10T10:00:00+03:00' }],
  createdAt: '2026-11-10T09:00:00+03:00',
};

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': status >= 400 ? 'application/problem+json' : 'application/json' },
  });
}

type Handler = (request: Request) => Response | Promise<Response>;

function stubApi(routes: Record<string, Handler>) {
  const fetchMock = vi.fn<(request: Request) => Promise<Response>>(async (request) => {
    const key = `${request.method} ${new URL(request.url).pathname.replace('/api/v1', '')}`;
    const handler = routes[key];
    if (!handler) throw new Error(`Unexpected call ${key}`);
    return handler(request);
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function withUser(ui: React.ReactNode, user: AuthState['user'] = ME) {
  const auth = { user, notice: null, signIn: vi.fn(), signOut: vi.fn() } as unknown as AuthState;
  return render(
    <MemoryRouter future={ROUTER_FUTURE}>
      <AuthContext.Provider value={auth}>{ui}</AuthContext.Provider>
    </MemoryRouter>,
  );
}

async function searchRides() {
  const user = userEvent.setup();
  await user.selectOptions(await screen.findByLabelText('Destination'), KONYA.id);
  await user.type(screen.getByLabelText('Departure'), '2026-11-12T08:00');
  await user.click(screen.getByRole('button', { name: 'Find rides' }));
  return user;
}

// The trips of these tests are on 12 November 2026.
beforeEach(() => vi.useFakeTimers({ toFake: ['Date'], now: new Date('2026-11-10T09:00:00+03:00') }));
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe('RideMatchesPage (US-41)', () => {
  it('AC1: lists matching rides with driver, departure time and free seats', async () => {
    const fetchMock = stubApi({ 'GET /locations': () => json([KONYA]), 'GET /rides/matches': () => json([RIDE]) });
    withUser(<RideMatchesPage />);
    await searchRides();

    expect(await screen.findByRole('heading', { name: 'Matching rides (1)' })).toBeInTheDocument();
    const ride = within(screen.getByTestId('ride'));
    expect(ride.getByText(sentence('Driver: Elif Demir · 06 FS 102 · Minibus'))).toBeInTheDocument();
    expect(ride.getByText('12 Nov, 08:00 → 13 Nov, 19:00 · departure difference: 0 min')).toBeInTheDocument();
    expect(ride.getByText('2 seats available')).toBeInTheDocument();

    const url = new URL(fetchMock.mock.calls[1]![0].url);
    expect(Object.fromEntries(url.searchParams)).toEqual({
      destinationId: KONYA.id,
      departAt: '2026-11-12T08:00:00+03:00',
      seats: '1',
      toleranceMinutes: '30',
    });
  });

  it('joins a ride and confirms it', async () => {
    stubApi({
      'GET /locations': () => json([KONYA]),
      'GET /rides/matches': () => json([RIDE]),
      'POST /reservations/r1/passengers': () => json(RESERVATION, 201),
    });
    withUser(<RideMatchesPage />);
    const user = await searchRides();
    await user.click(await screen.findByRole('button', { name: 'Join this ride with Elif Demir' }));

    expect(await screen.findByText('You joined the ride')).toBeInTheDocument();
    expect(screen.getByText(sentence('passenger on 06 FS 102 to Konya Campus'))).toBeInTheDocument();
    expect(screen.getByText('Joined')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Open My reservations' })).toHaveAttribute('href', '/reservations');
  });

  it('AC2: a full ride shows a clear error', async () => {
    stubApi({
      'GET /locations': () => json([KONYA]),
      'GET /rides/matches': () => json([RIDE]),
      'POST /reservations/r1/passengers': () =>
        json({ title: 'Seat capacity exceeded', status: 422, code: 'SEAT_CAPACITY_EXCEEDED', detail: '06 FS 102 is full (9/9).' }, 422),
    });
    withUser(<RideMatchesPage />);
    const user = await searchRides();
    await user.click(await screen.findByRole('button', { name: /Join this ride/ }));

    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('Could not join this ride: Seat capacity exceeded');
    expect(alert).toHaveTextContent('06 FS 102 is full (9/9).');
    expect(screen.getByRole('button', { name: /Join this ride/ })).toBeEnabled();
  });

  it('shows "already joined" from the server', async () => {
    stubApi({
      'GET /locations': () => json([KONYA]),
      'GET /rides/matches': () => json([RIDE]),
      'POST /reservations/r1/passengers': () => json({ title: 'Already joined', status: 409, code: 'ALREADY_JOINED', detail: 'You are already a passenger on this ride.' }, 409),
    });
    withUser(<RideMatchesPage />);
    const user = await searchRides();
    await user.click(await screen.findByRole('button', { name: /Join this ride/ }));
    expect(await screen.findByRole('alert')).toHaveTextContent('You are already a passenger on this ride.');
  });

  it('explains an empty result and checks the search form', async () => {
    const fetchMock = stubApi({ 'GET /locations': () => json([KONYA]), 'GET /rides/matches': () => json([]) });
    withUser(<RideMatchesPage />);
    const user = userEvent.setup();
    await screen.findByRole('option', { name: /Konya Campus/ });
    await user.click(screen.getByRole('button', { name: 'Find rides' }));
    expect(screen.getByText('Choose a destination.')).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(1);

    await searchRides();
    expect(await screen.findByText(/No ride matches this destination and time/)).toBeInTheDocument();
  });

  it('shows connection errors', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => Promise.reject(new TypeError('fetch failed'))));
    withUser(<RideMatchesPage />);
    expect(await screen.findByRole('alert')).toHaveTextContent('Server not reachable');
  });
});

describe('ReservationsPage', () => {
  const OWN = { ...RESERVATION, id: 'r2', requester: { id: 'u2', fullName: 'Colleague' }, passengers: [], status: 'ACTIVE', allowRideSharing: false };
  const DONE = { ...OWN, id: 'r3', status: 'COMPLETED' };
  const MINE = { ...OWN, id: 'r4', status: 'CONFIRMED' };
  const page = (content: unknown[]) => json({ content, page: { page: 0, size: 100, totalElements: content.length, totalPages: 1 } });

  it('lists own and joined trips with the next checklist step', async () => {
    stubApi({ 'GET /reservations': () => page([MINE, OWN, DONE, RESERVATION]) });
    withUser(<ReservationsPage />);

    expect(await screen.findByRole('heading', { name: 'My reservations', level: 1 })).toBeInTheDocument();
    const items = screen.getAllByTestId('reservation');
    expect(items).toHaveLength(4);
    expect(within(items[0]!).getByRole('link', { name: 'Start pickup for 06 FS 102' })).toHaveAttribute('href', '/handover/pickup?reservation=r4');
    expect(within(items[1]!).getByRole('link', { name: 'Start return for 06 FS 102' })).toHaveAttribute('href', '/handover/return?reservation=r2');
    expect(within(items[2]!).queryByRole('link')).not.toBeInTheDocument();
    // Joined as a passenger: no checklist for the passenger, the driver is shown.
    expect(within(items[3]!).getByText('Passenger')).toBeInTheDocument();
    expect(within(items[3]!).getByText(/Driver: Elif Demir/)).toBeInTheDocument();
    expect(within(items[3]!).queryByRole('link')).not.toBeInTheDocument();

    await userEvent.click(screen.getByRole('button', { name: 'Active (1)' }));
    expect(screen.getAllByTestId('reservation')).toHaveLength(1);
    await userEvent.click(screen.getByRole('button', { name: 'Cancelled (0)' }));
    expect(screen.getByText('No reservations with this status.')).toBeInTheDocument();
  });

  it('shows every reservation to the fleet manager without checklist actions', async () => {
    stubApi({ 'GET /reservations': () => page([RESERVATION]) });
    withUser(<ReservationsPage />, { ...ME, role: 'FLEET_MANAGER' });
    expect(await screen.findByRole('heading', { name: 'Reservations', level: 1 })).toBeInTheDocument();
    expect(screen.queryByRole('link', { name: /Start pickup/ })).not.toBeInTheDocument();
    expect(screen.getByText(/Driver: Elif Demir · 1 passenger · 1 free seat for ride sharing/)).toBeInTheDocument();
  });

  it('US-22: the owner cancels a confirmed trip after a second question, with a reason', async () => {
    let body: unknown;
    stubApi({
      'GET /reservations': () => page([MINE, OWN]),
      'POST /reservations/r4/cancel': async (request) => {
        body = await request.json();
        return json({ ...MINE, status: 'CANCELLED', cancelReason: 'Meeting moved' });
      },
    });
    withUser(<ReservationsPage />);
    const user = userEvent.setup();
    // The active trip has already started, so only the confirmed one can be cancelled.
    expect(await screen.findAllByRole('button', { name: /Cancel reservation/ })).toHaveLength(1);
    await user.click(screen.getByRole('button', { name: /Cancel reservation/ }));
    await user.click(screen.getByRole('button', { name: 'Go back' }));
    expect(body).toBeUndefined();

    await user.click(screen.getByRole('button', { name: /Cancel reservation/ }));
    await user.type(screen.getByLabelText('Reason (optional)'), 'Meeting moved');
    await user.click(screen.getByRole('button', { name: 'Yes, cancel it' }));
    expect(await screen.findByText(sentence('The reservation of 06 FS 102 is cancelled.'))).toBeInTheDocument();
    expect(screen.getByText('Cancelled: Meeting moved')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Cancelled (1)' })).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Cancel reservation/ })).not.toBeInTheDocument();
    expect(body).toEqual({ reason: 'Meeting moved' });
  });

  it('US-22: shows why a trip cannot be cancelled, in plain words', async () => {
    stubApi({
      'GET /reservations': () => page([MINE]),
      'POST /reservations/r4/cancel': () =>
        json({ title: 'Reservation cannot be cancelled', status: 409, detail: 'The vehicle has already been picked up (ACTIVE); the reservation cannot be cancelled.' }, 409),
    });
    withUser(<ReservationsPage />);
    await userEvent.click(await screen.findByRole('button', { name: /Cancel reservation/ }));
    await userEvent.click(screen.getByRole('button', { name: 'Yes, cancel it' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('already been picked up (active)');
    expect(screen.getByRole('button', { name: 'Yes, cancel it' })).toBeEnabled();
  });

  it('US-25: a passenger leaves the ride and the trip goes out of the list', async () => {
    const fetchMock = stubApi({
      'GET /reservations': () => page([MINE, RESERVATION]),
      'DELETE /reservations/r1/passengers/u2': () => new Response(null, { status: 204 }),
    });
    withUser(<ReservationsPage />);
    await userEvent.click(await screen.findByRole('button', { name: /Leave ride/ }));
    await userEvent.click(screen.getByRole('button', { name: 'Yes, leave the ride' }));
    expect(await screen.findByText('You left the ride to Konya Campus.')).toBeInTheDocument();
    expect(screen.getAllByTestId('reservation')).toHaveLength(1);
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it('US-25: keeps the trip when leaving fails', async () => {
    stubApi({
      'GET /reservations': () => page([RESERVATION]),
      'DELETE /reservations/r1/passengers/u2': () => json({ title: 'Invalid reservation state', status: 409, detail: 'Passengers can only be removed before the trip starts; the reservation status is ACTIVE.' }, 409),
    });
    withUser(<ReservationsPage />);
    await userEvent.click(await screen.findByRole('button', { name: /Leave ride/ }));
    await userEvent.click(screen.getByRole('button', { name: 'Yes, leave the ride' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('before the trip starts');
    expect(screen.getAllByTestId('reservation')).toHaveLength(1);
  });

  it('offers a trip request when there is nothing yet, and shows problems', async () => {
    stubApi({ 'GET /reservations': () => page([]) });
    withUser(<ReservationsPage />);
    expect(await screen.findByRole('link', { name: 'New trip request' })).toHaveAttribute('href', '/trips/new');
  });

  it('shows the server problem', async () => {
    stubApi({ 'GET /reservations': () => json({ title: 'Bad request', status: 400, detail: 'Unknown status.' }, 400) });
    withUser(<ReservationsPage />);
    expect(await screen.findByRole('alert')).toHaveTextContent('Unknown status.');
  });
});

describe('ride search rules', () => {
  it('needs a destination, a departure and at least one seat', () => {
    expect(validateSearch({ destinationId: '', departAt: '', seats: '0', toleranceMinutes: '30' })).toEqual({
      destinationId: 'Choose a destination.',
      departAt: 'Enter the departure date and time.',
      seats: 'Enter at least 1 seat.',
    });
    expect(validateSearch({ destinationId: 'x', departAt: '2026-11-12T08:00', seats: '2', toleranceMinutes: '30' })).toEqual({});
  });
});
