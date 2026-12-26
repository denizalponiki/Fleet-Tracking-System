import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { ROUTER_FUTURE } from '../App';
import { sentence } from '../test/sentence';
import { HandoverPage } from './HandoverPage';
import { kmLimitText, validateHandover, type Reservation } from './handover';

const ITEMS = [
  { code: 'TIRES', label: 'Tyres and tyre pressure', required: true },
  { code: 'LIGHTS', label: 'Lights', required: true },
  { code: 'DOCUMENTS', label: 'Vehicle documents', required: true },
  { code: 'CLEANLINESS', label: 'Cleanliness', required: false },
];
const TEMPLATES = [
  { type: 'PICKUP', items: ITEMS },
  { type: 'RETURN', items: ITEMS },
];

const RESERVATION: Reservation = {
  id: 'r1',
  vehicle: { id: 'v102', plate: '06 FS 102', type: 'MINIBUS', seatCount: 9, odometerKm: 59450, status: 'AVAILABLE' },
  requester: { id: 'u1', fullName: 'Elif Demir' },
  destination: { id: 'c042', name: 'Konya Campus', city: 'Konya', distanceKmFromBase: 200 },
  purpose: 'Laboratory visit',
  startAt: '2026-11-12T08:00:00+03:00',
  endAt: '2026-11-13T19:00:00+03:00',
  estimatedKm: 400,
  seatsNeeded: 7,
  seatsAvailable: 2,
  allowRideSharing: true,
  status: 'CONFIRMED',
  passengers: [],
  pickupOdometerKm: null,
  createdAt: '2026-11-10T09:00:00+03:00',
};
const ACTIVE: Reservation = { ...RESERVATION, status: 'ACTIVE', pickupOdometerKm: 59450 };

const RECORD = {
  id: 'h1',
  reservationId: 'r1',
  type: 'PICKUP',
  odometerKm: 59450,
  fuelLevelPercent: 80,
  items: [],
  recordedBy: { id: 'u1', fullName: 'Elif Demir' },
  recordedAt: '2026-11-12T08:05:00+03:00',
};

const RETURN_RESULT = {
  handover: { ...RECORD, id: 'h2', type: 'RETURN', odometerKm: 60020, fuelLevelPercent: 35 },
  tripKm: 570,
  kmLimitExceeded: true,
  vehicleStatus: 'IN_MAINTENANCE',
  maintenanceAlerts: [
    {
      id: 'a1',
      vehicleId: 'v102',
      plate: '06 FS 102',
      ruleCode: 'OIL_CHANGE',
      level: 'DUE',
      status: 'OPEN',
      message: '10,000 km service is due (60,000 km). The vehicle has been moved to maintenance.',
      odometerKmAtAlert: 60020,
      createdAt: '2026-11-13T18:40:00+03:00',
    },
  ],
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
    const url = new URL(request.url);
    const key = `${request.method} ${url.pathname.replace('/api/v1', '')}`;
    const handler = routes[key];
    if (!handler) throw new Error(`Unexpected call ${key}`);
    return handler(request);
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function renderAt(mode: 'pickup' | 'return', search = '?reservation=r1') {
  return render(
    <MemoryRouter initialEntries={[`/handover/${mode}${search}`]} future={ROUTER_FUTURE}>
      <Routes>
        <Route path="/handover/pickup" element={<HandoverPage key="pickup" mode="pickup" />} />
        <Route path="/handover/return" element={<HandoverPage key="return" mode="return" />} />
      </Routes>
    </MemoryRouter>,
  );
}

async function tickRequired(user: ReturnType<typeof userEvent.setup>) {
  await user.click(screen.getByRole('checkbox', { name: /Tyres and tyre pressure/ }));
  await user.click(screen.getByRole('checkbox', { name: /^Lights/ }));
  await user.click(screen.getByRole('checkbox', { name: /Vehicle documents/ }));
}

afterEach(() => vi.unstubAllGlobals());

describe('HandoverPage – pickup (US-42)', () => {
  it('AC1: shows the pickup template items for a CONFIRMED reservation and marks the required ones', async () => {
    stubApi({ 'GET /checklist-templates': () => json(TEMPLATES), 'GET /reservations/r1': () => json(RESERVATION) });
    renderAt('pickup');

    const checklist = await screen.findByRole('group', { name: 'Vehicle checklist' });
    const rows = within(checklist).getAllByRole('listitem');
    expect(rows).toHaveLength(4);
    expect(rows[0]).toHaveTextContent('Tyres and tyre pressureRequired');
    expect(rows[3]).toHaveTextContent('CleanlinessOptional');
    expect(screen.getByLabelText('Odometer (km)')).toHaveValue('59450');
    expect(screen.getByText('Must be ≥ current vehicle odometer (59,450 km)')).toBeInTheDocument();
    expect(screen.queryByText('Report damage (optional)')).not.toBeInTheDocument();
  });

  it('does not send the pickup until required items, mileage and fuel are valid', async () => {
    const fetchMock = stubApi({ 'GET /checklist-templates': () => json(TEMPLATES), 'GET /reservations/r1': () => json(RESERVATION) });
    renderAt('pickup');
    const user = userEvent.setup();
    await screen.findByRole('group', { name: 'Vehicle checklist' });

    await user.clear(screen.getByLabelText('Odometer (km)'));
    await user.type(screen.getByLabelText('Odometer (km)'), '59000');
    await user.click(screen.getByRole('button', { name: 'Confirm pickup' }));

    expect(screen.getByText('The odometer cannot be lower than 59,450 km.')).toBeInTheDocument();
    expect(screen.getByText('Enter a fuel level between 0 and 100.')).toBeInTheDocument();
    expect(screen.getByText('Tick every required item: Tyres and tyre pressure, Lights, Vehicle documents.')).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(2); // templates + reservation only
  });

  it('records the pickup and links to the return checklist', async () => {
    let body: unknown;
    stubApi({
      'GET /checklist-templates': () => json(TEMPLATES),
      'GET /reservations/r1': () => json(RESERVATION),
      'POST /reservations/r1/pickup': async (request) => {
        body = await request.json();
        return json(RECORD, 201);
      },
    });
    renderAt('pickup');
    const user = userEvent.setup();
    await screen.findByRole('group', { name: 'Vehicle checklist' });
    await user.type(screen.getByLabelText('Fuel level (%)'), '80');
    await tickRequired(user);
    await user.click(screen.getByRole('button', { name: 'Confirm pickup' }));

    expect(await screen.findByRole('heading', { name: 'Pickup recorded', level: 1 })).toBeInTheDocument();
    expect(screen.getByText(sentence('06 FS 102: 59,450 km, fuel 80%'))).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Go to return checklist' })).toHaveAttribute('href', '/handover/return?reservation=r1');
    expect(body).toEqual({
      odometerKm: 59450,
      fuelLevelPercent: 80,
      items: [
        { code: 'TIRES', ok: true },
        { code: 'LIGHTS', ok: true },
        { code: 'DOCUMENTS', ok: true },
        { code: 'CLEANLINESS', ok: false },
      ],
    });
  });

  it('shows the server problem, e.g. a decreased odometer', async () => {
    stubApi({
      'GET /checklist-templates': () => json(TEMPLATES),
      'GET /reservations/r1': () => json(RESERVATION),
      'POST /reservations/r1/pickup': () =>
        json(
          { title: 'Invalid mileage', status: 422, code: 'ODOMETER_DECREASED', detail: "The entered mileage (59,000 km) cannot be lower than the vehicle's recorded mileage (59,450 km)." },
          422,
        ),
    });
    renderAt('pickup');
    const user = userEvent.setup();
    await screen.findByRole('group', { name: 'Vehicle checklist' });
    await user.type(screen.getByLabelText('Fuel level (%)'), '80');
    await tickRequired(user);
    await user.click(screen.getByRole('button', { name: 'Confirm pickup' }));

    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid mileage');
  });

  it('warns when the reservation is not CONFIRMED', async () => {
    stubApi({ 'GET /checklist-templates': () => json(TEMPLATES), 'GET /reservations/r1': () => json(ACTIVE) });
    renderAt('pickup');
    expect(await screen.findByText('This reservation is active')).toBeInTheDocument();
  });

  it('lets the driver choose a CONFIRMED reservation when none is given', async () => {
    const fetchMock = stubApi({
      'GET /checklist-templates': () => json(TEMPLATES),
      'GET /reservations': () => json({ content: [RESERVATION], page: { page: 0, size: 20, totalElements: 1, totalPages: 1 } }),
      'GET /reservations/r1': () => json(RESERVATION),
    });
    renderAt('pickup', '');
    const user = userEvent.setup();

    await user.click(await screen.findByRole('button', { name: 'Start pickup for 06 FS 102' }));
    expect(await screen.findByRole('group', { name: 'Vehicle checklist' })).toBeInTheDocument();
    const list = fetchMock.mock.calls.map(([r]) => new URL(r.url)).find((u) => u.pathname.endsWith('/reservations'));
    expect(list?.searchParams.get('status')).toBe('CONFIRMED');
  });

  it('says so when there is nothing to pick up', async () => {
    stubApi({
      'GET /checklist-templates': () => json(TEMPLATES),
      'GET /reservations': () => json({ content: [], page: { page: 0, size: 20, totalElements: 0, totalPages: 0 } }),
    });
    renderAt('pickup', '');
    expect(await screen.findByText('You have no confirmed reservation to pick up.')).toBeInTheDocument();
  });
});

describe('HandoverPage – return (US-42)', () => {
  it('AC2: shows the "10,000 km service is due" alert and the km limit after the return', async () => {
    let body: unknown;
    stubApi({
      'GET /checklist-templates': () => json(TEMPLATES),
      'GET /reservations/r1': () => json(ACTIVE),
      'POST /reservations/r1/return': async (request) => {
        body = await request.json();
        return json(RETURN_RESULT, 201);
      },
    });
    renderAt('return');
    const user = userEvent.setup();
    await screen.findByRole('group', { name: 'Vehicle checklist' });
    expect(screen.getByText('Must be ≥ pickup odometer (59,450 km)')).toBeInTheDocument();
    await user.type(screen.getByLabelText('Odometer (km)'), '60020');
    await user.type(screen.getByLabelText('Fuel level (%)'), '35');
    await tickRequired(user);
    await user.click(screen.getByRole('button', { name: 'Confirm return' }));

    expect(await screen.findByRole('heading', { name: 'Return completed', level: 1 })).toBeInTheDocument();
    expect(screen.getByText('Trip distance: 570 km. Reservation status: completed.')).toBeInTheDocument();
    expect(screen.getByText('570 km is more than the estimate × 1.3 (400 × 1.3 = 520 km).')).toBeInTheDocument();
    const alert = within(screen.getByTestId('alert'));
    expect(alert.getByText(/10,000 km service is due/)).toBeInTheDocument();
    expect(alert.getByText('Oil change · odometer at alert: 60,020 km')).toBeInTheDocument();
    expect(screen.getAllByText('In maintenance')).toHaveLength(1);
    expect(body).toMatchObject({ odometerKm: 60020, fuelLevelPercent: 35, damages: [] });
  });

  it('sends reported damages and shows the out-of-service result for a SEVERE one (S8b)', async () => {
    let body: { damages?: unknown } = {};
    stubApi({
      'GET /checklist-templates': () => json(TEMPLATES),
      'GET /reservations/r1': () => json(ACTIVE),
      'POST /reservations/r1/return': async (request) => {
        body = await request.json();
        return json({ ...RETURN_RESULT, kmLimitExceeded: false, vehicleStatus: 'OUT_OF_SERVICE', maintenanceAlerts: [] }, 201);
      },
    });
    renderAt('return');
    const user = userEvent.setup();
    await screen.findByRole('group', { name: 'Vehicle checklist' });
    await user.type(screen.getByLabelText('Odometer (km)'), '60020');
    await user.type(screen.getByLabelText('Fuel level (%)'), '35');
    await tickRequired(user);

    await user.click(screen.getByRole('button', { name: '+ Add damage' }));
    await user.click(screen.getByRole('button', { name: 'Confirm return' }));
    expect(screen.getByText('Choose an area.')).toBeInTheDocument();
    expect(screen.getByText('Describe the damage in 3–500 characters.')).toBeInTheDocument();

    await user.selectOptions(screen.getByLabelText('Area'), 'FRONT');
    await user.selectOptions(screen.getByLabelText('Severity'), 'SEVERE');
    await user.type(screen.getByLabelText('Description'), 'Front bumper broken');
    await user.click(screen.getByRole('button', { name: 'Confirm return' }));

    expect(await screen.findByRole('heading', { name: 'Damage reported on return' })).toBeInTheDocument();
    expect(screen.getByText(/The vehicle is out of service until the fleet manager changes its status/)).toBeInTheDocument();
    expect(screen.queryByText('Km limit exceeded')).not.toBeInTheDocument();
    expect(body.damages).toEqual([{ area: 'FRONT', severity: 'SEVERE', description: 'Front bumper broken' }]);
  });

  it('can remove a damage before sending', async () => {
    stubApi({ 'GET /checklist-templates': () => json(TEMPLATES), 'GET /reservations/r1': () => json(ACTIVE) });
    renderAt('return');
    const user = userEvent.setup();
    await screen.findByRole('group', { name: 'Vehicle checklist' });
    await user.click(screen.getByRole('button', { name: '+ Add damage' }));
    expect(screen.getByRole('group', { name: 'Damage 1' })).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Remove damage 1' }));
    expect(screen.getByText('No damage reported.')).toBeInTheDocument();
  });

  it('reports a missing template and a server that cannot be reached', async () => {
    stubApi({ 'GET /checklist-templates': () => json([TEMPLATES[0]]), 'GET /reservations/r1': () => json(ACTIVE) });
    renderAt('return');
    expect(await screen.findByRole('alert')).toHaveTextContent('There is no return checklist template.');
  });

  it('shows a connection error', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => Promise.reject(new TypeError('fetch failed'))));
    renderAt('return');
    expect(await screen.findByRole('alert')).toHaveTextContent('Server not reachable');
  });
});

describe('handover helpers', () => {
  it('validates mileage, fuel, required items and damages', () => {
    const ok = { odometerKm: '60020', fuelLevelPercent: '35', checked: ['TIRES', 'LIGHTS', 'DOCUMENTS'], damages: [] };
    expect(validateHandover(ok, ITEMS, 59450)).toEqual({});
    expect(validateHandover({ ...ok, fuelLevelPercent: '101' }, ITEMS, 59450).fuelLevelPercent).toBeDefined();
    expect(validateHandover({ ...ok, odometerKm: 'abc' }, ITEMS, null).odometerKm).toBe('Enter the odometer reading in km.');
    expect(validateHandover({ ...ok, damages: [{ area: 'FRONT', severity: 'MINOR', description: 'ok' }] }, ITEMS, null).damages).toEqual([
      { description: 'Describe the damage in 3–500 characters.' },
    ]);
  });

  it('explains the km limit', () => {
    expect(kmLimitText(570, 400)).toBe('570 km is more than the estimate × 1.3 (400 × 1.3 = 520 km).');
  });
});
