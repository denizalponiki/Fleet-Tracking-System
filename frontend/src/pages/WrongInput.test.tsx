import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, useNavigate } from 'react-router-dom';
import { App, ROUTER_FUTURE } from '../App';
import { AuthProvider } from '../auth/AuthContext';
import { validateFuel } from './fuel';
import { validateService } from './maintenance';
import { odometerDoubt, priceDoubt } from './secondLook';
import { nextQuarter, departureError, validateTrip } from './trip';
import { validateLicense, validateUser } from './users';

const KONYA = { id: 'konya', name: 'Konya Campus', city: 'Konya', distanceKmFromBase: 200 };
const VEHICLE = { id: 'v102', plate: '06 FS 102', type: 'MINIBUS', seatCount: 9, fuelType: 'DIESEL', tankCapacityLiters: 90, requiredLicenseClass: 'D1', odometerKm: 59450, status: 'AVAILABLE', maintenance: { overallStatus: 'OK' } };
const RESERVATION = {
  id: 'r1', vehicle: VEHICLE, requester: { id: 'u1', fullName: 'Elif Demir' }, destination: KONYA, purpose: 'Campus visit',
  startAt: '2026-11-12T08:00:00+03:00', endAt: '2026-11-12T19:00:00+03:00', estimatedKm: 400, seatsNeeded: 1, seatsAvailable: 8,
  allowRideSharing: true, status: 'CONFIRMED', passengers: [], createdAt: '2026-11-10T09:00:00+03:00',
};
const PAGE = { page: 0, size: 100, totalElements: 1, totalPages: 1 };

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': status >= 400 ? 'application/problem+json' : 'application/json' } });
}

type Handler = (request: Request) => Response | Promise<Response>;

function stubApi(role: string, routes: Record<string, Handler> = {}) {
  const all: Record<string, Handler> = {
    'POST /auth/login': () => json({ accessToken: 't', tokenType: 'Bearer', expiresIn: 3600, user: { id: 'u1', email: 'e@campus.edu.tr', fullName: 'Elif Demir', role } }),
    'GET /locations': () => json([KONYA]),
    'GET /vehicles/recommendations': () => json({ recommended: [{ vehicle: VEHICLE, score: 1, warnings: [] }], blocked: [] }),
    'POST /reservations': () => json(RESERVATION, 201),
    'GET /vehicles': () => json({ content: [VEHICLE], page: PAGE }),
    'GET /vehicles/v102/fuel-receipts': () => json([]),
    'GET /maintenance/alerts': () => json({ content: [], page: { ...PAGE, totalElements: 0 } }),
    'GET /checklist-templates': () => json([{ type: 'PICKUP', items: [{ code: 'LIGHTS', label: 'Lights', required: true }] }]),
    'GET /reservations/r1': () => json(RESERVATION),
    ...routes,
  };
  const calls: string[] = [];
  vi.stubGlobal('fetch', vi.fn(async (request: Request) => {
    const key = `${request.method} ${new URL(request.url).pathname.replace('/api/v1', '')}`;
    calls.push(key);
    return all[key] ? all[key](request) : json({ title: 'Not found', status: 404 }, 404);
  }));
  return calls;
}

function BackButton() {
  const navigate = useNavigate();
  return <button type="button" onClick={() => navigate(-1)}>browser back</button>;
}

async function signInAt(path: string) {
  render(
    <MemoryRouter initialEntries={[path]} future={ROUTER_FUTURE}>
      <BackButton />
      <AuthProvider>
        <App />
      </AuthProvider>
    </MemoryRouter>,
  );
  const user = userEvent.setup();
  await user.type(screen.getByLabelText('Email'), 'e@campus.edu.tr');
  await user.type(screen.getByLabelText('Password'), 'secret123{Enter}');
  return user;
}

// The trips of these tests are on 12 November 2026.
beforeEach(() => vi.useFakeTimers({ toFake: ['Date'], now: new Date('2026-11-10T09:07:00+03:00') }));
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe('finding the way', () => {
  it('returns to the exact page that asked for sign-in, with its query', async () => {
    stubApi('STAFF');
    await signInAt('/handover/pickup?reservation=r1');
    expect(await screen.findByLabelText('Odometer (km)')).toHaveValue('59450');
  });

  it('says so when a page does not exist', () => {
    stubApi('STAFF');
    render(
      <MemoryRouter initialEntries={['/no-such-page']} future={ROUTER_FUTURE}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>,
    );
    expect(screen.getByRole('heading', { name: 'Page not found' })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Go to the start page' })).toHaveAttribute('href', '/');
  });

  it('Back goes from the recommendation to the filled-in form, and from the reservation to an empty one', async () => {
    stubApi('STAFF');
    const user = await signInAt('/trips/new');
    await user.selectOptions(await screen.findByLabelText('Destination'), await screen.findByRole('option', { name: /Konya/ }));
    await user.type(screen.getByLabelText('Start'), '2026-11-12T08:00');
    await user.type(screen.getByLabelText('End'), '2026-11-12T19:00');
    await user.type(screen.getByLabelText('Seats needed'), '1');
    await user.type(screen.getByLabelText('Purpose'), 'Campus visit');
    await user.click(screen.getByRole('button', { name: 'Find suitable vehicles' }));
    await screen.findByRole('heading', { name: 'Vehicle recommendation' });
    await user.click(screen.getByRole('button', { name: 'browser back' }));
    expect(screen.getByLabelText('Purpose')).toHaveValue('Campus visit');

    await user.click(screen.getByRole('button', { name: 'Find suitable vehicles' }));
    await user.click(await screen.findByRole('button', { name: 'Reserve 06 FS 102' }));
    await screen.findByRole('heading', { name: 'Reservation confirmed', level: 1 });
    await user.click(screen.getByRole('button', { name: 'browser back' }));
    expect(screen.getByLabelText('Purpose')).toHaveValue('');
  });

  it('opens and closes the menu of small screens with the keyboard', async () => {
    stubApi('STAFF');
    const user = await signInAt('/trips/new');
    const opener = await screen.findByRole('button', { name: 'Menu' });
    await user.click(opener);
    const dialog = screen.getByRole('dialog', { name: 'Menu' });
    expect(dialog).toContainElement(document.activeElement as HTMLElement);
    await user.tab({ shift: true });
    expect(dialog).toContainElement(document.activeElement as HTMLElement);
    await user.keyboard('{Escape}');
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    expect(opener).toHaveFocus();

    await user.click(opener);
    await user.click(within(screen.getByRole('dialog')).getByRole('link', { name: 'New trip request' }));
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });
});

describe('when something fails', () => {
  it('Try again loads the page once more without a new sign-in', async () => {
    let up = false;
    stubApi('FLEET_MANAGER', { 'GET /vehicles': () => (up ? json({ content: [VEHICLE], page: PAGE }) : json({ title: 'Server error', status: 500, detail: 'Try later.' }, 500)) });
    const user = await signInAt('/vehicles');
    expect(await screen.findByRole('alert')).toHaveTextContent('Server error');
    up = true;
    await user.click(screen.getByRole('button', { name: 'Try again' }));
    expect(await screen.findByRole('heading', { name: '06 FS 102' })).toBeInTheDocument();
  });

  it('Try again in the fuel history keeps the form next to it', async () => {
    let up = false;
    stubApi('STAFF', { 'GET /vehicles/v102/fuel-receipts': () => (up ? json([]) : json({ title: 'Server error', status: 500, detail: 'Try later.' }, 500)) });
    const user = await signInAt('/fuel-receipts');
    await user.selectOptions(await screen.findByLabelText('Vehicle'), await screen.findByRole('option', { name: /06 FS 102/ }));
    await user.type(screen.getByLabelText('Litres'), '40');
    await screen.findByText('Server error');
    up = true;
    await user.click(screen.getByRole('button', { name: 'Try again' }));
    expect(await screen.findByText('No fuel receipts in this period.')).toBeInTheDocument();
    expect(screen.getByLabelText('Litres')).toHaveValue('40');
  });

  it('a page that crashes leaves the menu usable', async () => {
    vi.spyOn(console, 'error').mockImplementation(() => undefined);
    stubApi('FLEET_MANAGER', { 'GET /vehicles': () => json({ content: [{ id: 'broken' }], page: PAGE }) });
    const user = await signInAt('/vehicles');
    expect(await screen.findByRole('alert')).toHaveTextContent('This page could not be shown');
    await user.click(screen.getByRole('link', { name: 'Users & licences' }));
    expect(await screen.findByRole('heading', { name: 'Users & licences' })).toBeInTheDocument();
    vi.restoreAllMocks();
  });

  it('shows and hides the password', async () => {
    render(
      <MemoryRouter initialEntries={['/login']} future={ROUTER_FUTURE}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>,
    );
    expect(screen.getByLabelText('Password')).toHaveAttribute('type', 'password');
    await userEvent.click(screen.getByRole('button', { name: 'Show password' }));
    expect(screen.getByLabelText('Password')).toHaveAttribute('type', 'text');
    await userEvent.click(screen.getByRole('button', { name: 'Hide password' }));
    expect(screen.getByLabelText('Password')).toHaveAttribute('type', 'password');
  });

  it('tells who can help with a forgotten password', async () => {
    render(
      <MemoryRouter initialEntries={['/login']} future={ROUTER_FUTURE}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>,
    );
    const forgot = screen.getByRole('button', { name: 'Forgot your password?' });
    expect(screen.queryByText('Ask your fleet manager')).not.toBeInTheDocument();
    await userEvent.click(forgot);
    expect(screen.getByText('Ask your fleet manager')).toBeInTheDocument();
    expect(forgot).toHaveAttribute('aria-expanded', 'true');
    await userEvent.click(forgot);
    expect(screen.queryByText('Ask your fleet manager')).not.toBeInTheDocument();
  });
});

describe('numbers that cannot be right', () => {
  it('asks once before saving an odometer with a digit too many', async () => {
    vi.setSystemTime(new Date('2026-11-12T06:00:00+03:00'));
    const calls = stubApi('STAFF', { 'POST /reservations/r1/pickup': () => json({ title: 'Stopped', status: 409, detail: 'Test ends here.' }, 409) });
    const user = await signInAt('/handover/pickup?reservation=r1');
    await user.type(await screen.findByLabelText('Odometer (km)'), '0');
    await user.type(screen.getByLabelText('Fuel level (%)'), '80');
    await user.click(screen.getByRole('checkbox', { name: /Lights/ }));
    await user.click(screen.getByRole('button', { name: 'Confirm pickup' }));
    expect(screen.getByText('Is this number right?')).toBeInTheDocument();
    expect(calls).not.toContain('POST /reservations/r1/pickup');
    await user.click(screen.getByRole('button', { name: 'Confirm pickup' }));
    expect(await screen.findByText('Test ends here.')).toBeInTheDocument();
    expect(calls).toContain('POST /reservations/r1/pickup');
  });

  it('keeps a pickup closed until 2 hours before the trip (US-26)', async () => {
    vi.setSystemTime(new Date('2026-11-12T05:59:00+03:00'));
    stubApi('STAFF');
    await signInAt('/handover/pickup?reservation=r1');
    expect(await screen.findByText('Pickup is not open yet')).toBeInTheDocument();
    expect(screen.getByText(/at most 2 hours before the trip, from 12 Nov 2026, 06:00/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Confirm pickup' })).toBeDisabled();
  });

  it('doubts a jump of the odometer and a strange fuel price', () => {
    expect(odometerDoubt('60020', 59450)).toBeNull();
    expect(odometerDoubt('594500', 59450)).toBe('The odometer is 535,050 km higher than the last reading (59,450 km).');
    expect(odometerDoubt('594500', undefined)).toBeNull();
    expect(priceDoubt('48.5', '2134')).toBeNull();
    expect(priceDoubt('0.01', '1700')).toBe('The receipt comes to 170,000.00 TRY per litre.');
    expect(priceDoubt('', '1700')).toBeNull();
  });
});

describe('dates that cannot be right', () => {
  const now = '2026-11-10T09:07';

  it('departure: not in the past, not years ahead', () => {
    expect(departureError('2026-11-10T09:15', now)).toBeNull();
    expect(departureError('2026-11-10T09:00', now)).toBe('This time has already passed.');
    expect(departureError('2026-11-09T09:00', now)).toBe('This time has already passed.');
    expect(departureError('2099-01-01T09:00', now)).toBe('Choose a date within the next 12 months.');
    expect(departureError('275760-01-01T09:00', now)).toBe('Choose a date within the next 12 months.');
    expect(nextQuarter(now)).toBe('2026-11-10T09:15');
    expect(nextQuarter('2026-11-10T09:15')).toBe('2026-11-10T09:30');
    expect(nextQuarter('2026-12-31T23:50')).toBe('2027-01-01T00:00');
  });

  it('trip: the distance must reach the destination', () => {
    const form = { destinationId: 'konya', startAt: '2026-11-12T08:00', endAt: '2026-11-12T19:00', seats: '1', estimatedKm: '1', purpose: 'Visit', allowRideSharing: true };
    expect(validateTrip(form, 200, now)).toEqual({ estimatedKm: 'The destination alone is 200 km away; enter the round trip.' });
    expect(validateTrip({ ...form, estimatedKm: '400' }, 200, now)).toEqual({});
  });

  it('fuel, service and licence: no year 1900 or 9999', () => {
    const fuel = { vehicleId: 'v', liters: '40', totalPrice: '1700', odometerKm: '1', fullTank: true, station: '', filledAt: '1900-01-01T10:00' };
    expect(validateFuel(fuel, now).filledAt).toMatch(/more than a year ago/);
    const service = { vehicleId: 'v', ruleCodes: ['OIL_CHANGE'], odometerKm: '60000', performedAt: '1900-01-01', cost: '', workshop: '', notes: '' };
    expect(validateService(service, undefined, '2026-11-10').performedAt).toMatch(/more than 5 years ago/);
    const license = { licenseClass: 'B', licenseNumber: '😀 <b>', issuedAt: '0001-01-01', expiresAt: '9999-12-31' } as const;
    expect(Object.keys(validateLicense(license, '2026-11-10'))).toEqual(['licenseNumber', 'issuedAt', 'expiresAt']);
    expect(validateUser({ fullName: 'Can Kaya', email: 'can@campus.edu.tr', role: 'STAFF', department: '', password: '         ' })).toHaveProperty('password');
  });
});
