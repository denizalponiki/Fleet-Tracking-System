import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { ROUTER_FUTURE } from '../App';
import { sentence } from '../test/sentence';
import { TripRequestPage } from './TripRequestPage';
import { formatRange, toOffsetIso, validateTrip, EMPTY_TRIP, type Location, type RecommendationResult } from './trip';

const KONYA: Location = { id: '9c2b0000-0000-4000-8000-00000000c042', name: 'Konya Campus', city: 'Konya', distanceKmFromBase: 200 };
const ISTANBUL: Location = { id: '9c2b0000-0000-4000-8000-00000000c044', name: 'Istanbul Campus', city: 'Istanbul', distanceKmFromBase: 450 };

const RESULT: RecommendationResult = {
  query: { startAt: '2026-11-12T08:00:00+03:00', endAt: '2026-11-13T19:00:00+03:00', seats: 7, estimatedKm: 400 },
  recommended: [
    {
      vehicle: { id: 'v102', plate: '06 FS 102', type: 'MINIBUS', seatCount: 9, odometerKm: 59450, status: 'AVAILABLE' },
      score: 0.72,
      warnings: [{ code: 'MAINTENANCE_DUE_SOON', message: 'Oil change due in 550 km.' }],
    },
  ],
  blocked: [
    {
      vehicle: { id: 'v101', plate: '06 FS 101', type: 'MINIBUS', seatCount: 9, odometerKm: 39900, status: 'AVAILABLE' },
      reasons: [{ code: 'MAINTENANCE_DUE', message: 'Oil change due in 100 km; the trip needs 400 km plus a 100 km safety buffer.' }],
    },
    {
      vehicle: { id: 'v103', plate: '06 FS 103', type: 'SEDAN', seatCount: 5, odometerKm: 12300, status: 'AVAILABLE' },
      reasons: [{ code: 'INSUFFICIENT_SEATS', message: 'The vehicle has 5 seats; 7 are needed.' }],
    },
  ],
};

const RESERVATION = {
  id: 'r1',
  vehicle: RESULT.recommended[0].vehicle,
  requester: { id: 'u1', fullName: 'Elif Demir' },
  destination: KONYA,
  purpose: 'Laboratory visit at the Konya campus',
  startAt: '2026-11-12T08:00:00+03:00',
  endAt: '2026-11-13T19:00:00+03:00',
  estimatedKm: 400,
  seatsNeeded: 7,
  seatsAvailable: 2,
  allowRideSharing: true,
  status: 'CONFIRMED',
  passengers: [],
  createdAt: '2026-11-10T09:00:00+03:00',
};

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': status >= 400 ? 'application/problem+json' : 'application/json' },
  });
}

type Handler = (request: Request) => Response | Promise<Response>;

/** Routes each API call by method + path; unknown calls fail the test loudly. */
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

function renderPage() {
  return render(
    <MemoryRouter future={ROUTER_FUTURE}>
      <TripRequestPage />
    </MemoryRouter>,
  );
}

async function fillForm() {
  const user = userEvent.setup();
  await user.selectOptions(await screen.findByLabelText('Destination'), KONYA.id);
  await user.type(screen.getByLabelText('Start'), '2026-11-12T08:00');
  await user.type(screen.getByLabelText('End'), '2026-11-13T19:00');
  await user.type(screen.getByLabelText('Seats needed'), '7');
  await user.type(screen.getByLabelText('Purpose'), 'Laboratory visit at the Konya campus');
  return user;
}

// The trips of these tests are on 12 November 2026.
beforeEach(() => vi.useFakeTimers({ toFake: ['Date'], now: new Date('2026-11-10T09:00:00+03:00') }));
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe('TripRequestPage (US-40)', () => {
  it('suggests the round-trip distance when a destination is chosen', async () => {
    stubApi({ 'GET /locations': () => json([KONYA, ISTANBUL]) });
    renderPage();
    const user = userEvent.setup();

    expect(await screen.findByRole('option', { name: 'Konya Campus (Konya · 200 km from base)' })).toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText('Destination'), KONYA.id);
    expect(screen.getByLabelText('Estimated distance (km)')).toHaveValue('400');

    await user.clear(screen.getByLabelText('Estimated distance (km)'));
    await user.type(screen.getByLabelText('Estimated distance (km)'), '420');
    await user.selectOptions(screen.getByLabelText('Destination'), ISTANBUL.id);
    expect(screen.getByLabelText('Estimated distance (km)')).toHaveValue('420');
  });

  it('offers quarter hours in the time pickers and starts the end picker at the start', async () => {
    stubApi({ 'GET /locations': () => json([KONYA]) });
    renderPage();
    const user = userEvent.setup();
    expect(await screen.findByLabelText('Start')).toHaveAttribute('step', '900');
    expect(screen.getByLabelText('End')).toHaveAttribute('step', '900');
    expect(screen.getByLabelText('End')).not.toHaveAttribute('min');
    await user.type(screen.getByLabelText('Start'), '2026-11-12T08:00');
    expect(screen.getByLabelText('End')).toHaveAttribute('min', '2026-11-12T08:00');
  });

  it('shows field errors next to the inputs and does not call the API', async () => {
    const fetchMock = stubApi({ 'GET /locations': () => json([KONYA]) });
    renderPage();
    await screen.findByRole('option', { name: /Konya Campus/ });

    await userEvent.click(screen.getByRole('button', { name: 'Find suitable vehicles' }));

    expect(screen.getByText('Choose a destination.')).toBeInTheDocument();
    expect(screen.getByText('Enter the start date and time.')).toBeInTheDocument();
    expect(screen.getByText('Describe the purpose in 3–200 characters.')).toBeInTheDocument();
    expect(screen.getByLabelText('Destination')).toHaveAttribute('aria-invalid', 'true');
    expect(fetchMock).toHaveBeenCalledTimes(1); // only GET /locations
  });

  it('AC1: shows recommended vehicles and blocked vehicles with their reasons', async () => {
    const fetchMock = stubApi({
      'GET /locations': () => json([KONYA]),
      'GET /vehicles/recommendations': () => json(RESULT),
    });
    renderPage();
    const user = await fillForm();
    await user.click(screen.getByRole('button', { name: 'Find suitable vehicles' }));

    expect(await screen.findByRole('heading', { name: 'Vehicle recommendation', level: 1 })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Recommended (1)' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'Not available for this trip (2)' })).toBeInTheDocument();

    const recommended = within(screen.getByTestId('recommended'));
    expect(recommended.getByRole('heading', { name: '06 FS 102' })).toBeInTheDocument();
    expect(recommended.getByText('Maintenance due soon')).toBeInTheDocument();
    expect(recommended.getByText('score 0.72')).toBeInTheDocument();

    const blocked = screen.getAllByTestId('blocked');
    expect(within(blocked[0]).getByText('Maintenance due')).toBeInTheDocument();
    expect(within(blocked[0]).getByText(/plus a 100 km safety buffer/)).toBeInTheDocument();
    expect(within(blocked[1]).getByText('Insufficient seats')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Reserve 06 FS 101' })).not.toBeInTheDocument();

    const url = new URL((fetchMock.mock.calls[1][0]).url);
    expect(Object.fromEntries(url.searchParams)).toEqual({
      startAt: '2026-11-12T08:00:00+03:00',
      endAt: '2026-11-13T19:00:00+03:00',
      seats: '7',
      estimatedKm: '400',
      destinationId: KONYA.id,
    });
  });

  it('does not reserve when the start has passed in the meantime', async () => {
    const fetchMock = stubApi({ 'GET /locations': () => json([KONYA]), 'GET /vehicles/recommendations': () => json(RESULT) });
    renderPage();
    const user = await fillForm();
    await user.click(screen.getByRole('button', { name: 'Find suitable vehicles' }));
    const reserve = await screen.findByRole('button', { name: 'Reserve 06 FS 102' });
    vi.setSystemTime(new Date('2026-11-12T08:01:00+03:00'));
    await user.click(reserve);
    expect(screen.getByText('The start time has passed')).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(2); // locations and recommendations, no reservation
  });

  it('AC2: reserving a recommended vehicle shows the confirmation', async () => {
    let body: unknown;
    stubApi({
      'GET /locations': () => json([KONYA]),
      'GET /vehicles/recommendations': () => json(RESULT),
      'POST /reservations': async (request) => {
        body = await request.json();
        return json(RESERVATION, 201);
      },
    });
    renderPage();
    const user = await fillForm();
    await user.click(screen.getByRole('button', { name: 'Find suitable vehicles' }));
    await user.click(await screen.findByRole('button', { name: 'Reserve 06 FS 102' }));

    expect(await screen.findByRole('heading', { name: 'Reservation confirmed', level: 1 })).toBeInTheDocument();
    expect(screen.getByText(sentence('06 FS 102 is reserved for 12 Nov, 08:00 → 13 Nov, 19:00. Status: confirmed.'))).toBeInTheDocument();
    expect(screen.getByText('7 needed · 2 free seats offered for ride sharing')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Start pickup checklist' })).toHaveAttribute('href', '/handover/pickup?reservation=r1');
    expect(body).toEqual({
      vehicleId: 'v102',
      destinationId: KONYA.id,
      purpose: 'Laboratory visit at the Konya campus',
      startAt: '2026-11-12T08:00:00+03:00',
      endAt: '2026-11-13T19:00:00+03:00',
      estimatedKm: 400,
      seatsNeeded: 7,
      allowRideSharing: true,
    });

    await user.click(screen.getByRole('button', { name: 'New trip request' }));
    expect(screen.getByLabelText('Destination')).toHaveValue('');
  });

  it('shows the server problem when the vehicle can no longer be reserved', async () => {
    stubApi({
      'GET /locations': () => json([KONYA]),
      'GET /vehicles/recommendations': () => json(RESULT),
      'POST /reservations': () =>
        json(
          { title: 'Reservation conflict', status: 409, code: 'RESERVATION_CONFLICT', detail: '06 FS 102 is already reserved between 2026-11-12 08:00 and 2026-11-13 19:00.' },
          409,
        ),
    });
    renderPage();
    const user = await fillForm();
    await user.click(screen.getByRole('button', { name: 'Find suitable vehicles' }));
    await user.click(await screen.findByRole('button', { name: 'Reserve 06 FS 102' }));

    expect(await screen.findByRole('alert')).toHaveTextContent('06 FS 102 is already reserved');
    expect(screen.getByRole('heading', { name: 'Vehicle recommendation', level: 1 })).toBeInTheDocument();
  });

  it('keeps the values when the request is edited, and explains an empty result', async () => {
    stubApi({
      'GET /locations': () => json([KONYA]),
      'GET /vehicles/recommendations': () => json({ ...RESULT, recommended: [] }),
    });
    renderPage();
    const user = await fillForm();
    await user.click(screen.getByRole('button', { name: 'Find suitable vehicles' }));

    expect(await screen.findByText(/No vehicle fits this trip/)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Edit request' }));
    expect(screen.getByLabelText('Seats needed')).toHaveValue('7');
    expect(screen.getByLabelText('Purpose')).toHaveValue('Laboratory visit at the Konya campus');
  });

  it('shows connection errors for the destinations and the search', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => Promise.reject(new TypeError('fetch failed'))));
    renderPage();
    expect(await screen.findByRole('alert')).toHaveTextContent('Server not reachable');
    expect(screen.getByRole('button', { name: 'Find suitable vehicles' })).toBeDisabled();
  });

  it('shows the API problem when the search fails', async () => {
    stubApi({
      'GET /locations': () => json([KONYA]),
      'GET /vehicles/recommendations': () => json({ title: 'Validation failed', status: 400, detail: 'endAt must be after startAt.' }, 400),
    });
    renderPage();
    const user = await fillForm();
    await user.click(screen.getByRole('button', { name: 'Find suitable vehicles' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('endAt must be after startAt.');
  });
});

describe('trip helpers', () => {
  it('validates the limits of NewReservation', () => {
    const valid = {
      ...EMPTY_TRIP,
      destinationId: KONYA.id,
      startAt: '2026-11-12T08:00',
      endAt: '2026-11-13T19:00',
      seats: '7',
      estimatedKm: '400',
      purpose: 'Lab',
    };
    expect(validateTrip(valid)).toEqual({});
    expect(validateTrip({ ...valid, endAt: '2026-11-12T07:00' }).endAt).toBe('The end must be after the start.');
    expect(validateTrip({ ...valid, endAt: '2026-11-27T08:01' }).endAt).toBe('The trip can last at most 14 days.');
    expect(validateTrip({ ...valid, seats: '61' }).seats).toBe('Enter 1–60 seats, driver included.');
    expect(validateTrip({ ...valid, seats: '2.5' }).seats).toBe('Enter 1–60 seats, driver included.');
    expect(validateTrip({ ...valid, estimatedKm: '0' }).estimatedKm).toBe('Enter a distance between 1 and 5000 km.');
    expect(validateTrip({ ...valid, purpose: '  ab ' }).purpose).toBe('Describe the purpose in 3–200 characters.');
  });

  it('adds the local offset and formats the range', () => {
    expect(toOffsetIso('2026-11-12T08:00')).toBe('2026-11-12T08:00:00+03:00');
    expect(formatRange('2026-11-12T08:00:00+03:00', '2026-11-13T19:00:00+03:00')).toBe('12 Nov, 08:00 → 13 Nov, 19:00');
  });
});
