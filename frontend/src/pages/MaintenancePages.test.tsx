import { act, render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { App, ROUTER_FUTURE } from '../App';
import { AuthProvider } from '../auth/AuthContext';
import { ALERT_POLL_MS, useOpenAlerts } from '../maintenance/openAlerts';
import { OpenAlertsProvider } from '../maintenance/OpenAlertsProvider';
import { sentence } from '../test/sentence';
import { MaintenanceCalendarPage } from './MaintenanceCalendarPage';
import { formatDay, monthGrid, monthRange, recordServiceLink, shiftMonth, validateService, type MaintenanceAlert } from './maintenance';
import { RecordServicePage } from './RecordServicePage';

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': status >= 400 ? 'application/problem+json' : 'application/json' },
  });
}

const page = (content: unknown[]) => ({ content, page: { page: 0, size: 100, totalElements: content.length, totalPages: 1 } });

const OFFICER = { id: 'u2', email: 'officer@campus.edu.tr', fullName: 'Maintenance Officer', role: 'MAINTENANCE_OFFICER' };
const MANAGER = { ...OFFICER, fullName: 'Fleet Manager', role: 'FLEET_MANAGER' };

const DUE: MaintenanceAlert = {
  id: 'a1',
  vehicleId: 'v102',
  plate: '06 FS 102',
  ruleCode: 'OIL_CHANGE',
  level: 'DUE',
  status: 'OPEN',
  message: '10,000 km service is due (60,000 km). The vehicle has been moved to maintenance.',
  odometerKmAtAlert: 60020,
  createdAt: '2026-11-13T18:40:00+03:00',
};
const DUE_SOON: MaintenanceAlert = {
  ...DUE,
  id: 'a2',
  vehicleId: 'v101',
  plate: '06 FS 101',
  level: 'DUE_SOON',
  message: 'Oil change due in 100 km.',
  odometerKmAtAlert: null,
};

const VEHICLE_102 = {
  id: 'v102',
  plate: '06 FS 102',
  type: 'MINIBUS',
  seatCount: 9,
  fuelType: 'DIESEL',
  tankCapacityLiters: 90,
  requiredLicenseClass: 'B',
  odometerKm: 60020,
  status: 'IN_MAINTENANCE',
  maintenance: { overallStatus: 'DUE', nextRuleCode: 'OIL_CHANGE', remainingKm: -20, remainingDays: null },
};
const RULES = [
  { id: 'r1', code: 'OIL_CHANGE', name: 'Periodic oil service', intervalKm: 10000, active: true },
  { id: 'r2', code: 'TIRE_LIFE', name: 'Tyre life', intervalKm: 40000, active: true },
  { id: 'r3', code: 'OLD_RULE', name: 'Retired rule', intervalKm: 1000, active: false },
];

type Handler = (request: Request) => Response | Promise<Response>;

/** A small fake backend: routes by method + path; open alerts are state so a service can resolve them. */
function fakeBackend(user = OFFICER, extra: Record<string, Handler> = {}) {
  let open = [DUE, DUE_SOON];
  let recordBody: unknown;
  const routes: Record<string, Handler> = {
    'POST /auth/login': () => json({ accessToken: 't', tokenType: 'Bearer', expiresIn: 3600, user }),
    'GET /maintenance/alerts': (r) => {
      const q = new URL(r.url).searchParams;
      const list = q.get('status') === 'RESOLVED' ? [{ ...DUE, status: 'RESOLVED', resolvedAt: '2026-11-14T10:00:00+03:00' }] : open;
      return json({ ...page(list.slice(0, Number(q.get('size') ?? 100))), page: { page: 0, size: 1, totalElements: list.length, totalPages: 1 } });
    },
    'GET /vehicles': () => json(page([VEHICLE_102])),
    'GET /maintenance/rules': () => json(RULES),
    'POST /maintenance/records': async (r) => {
      recordBody = await r.json();
      open = open.filter((a) => a.id !== 'a1');
      return json(
        { id: 'm1', vehicleId: 'v102', ruleCodes: ['OIL_CHANGE'], odometerKm: 60025, performedAt: '2026-11-14', recordedBy: { id: 'u2', fullName: 'MO' }, resolvedAlertIds: ['a1'], vehicleStatus: 'AVAILABLE' },
        201,
      );
    },
    ...extra,
  };
  const fetchMock = vi.fn<(request: Request) => Promise<Response>>(async (request) => {
    const key = `${request.method} ${new URL(request.url).pathname.replace('/api/v1', '')}`;
    const handler = routes[key];
    if (!handler) throw new Error(`Unexpected call ${key}`);
    return handler(request);
  });
  vi.stubGlobal('fetch', fetchMock);
  return { fetchMock, recordBody: () => recordBody };
}

async function signInAt(path: string) {
  render(
    <MemoryRouter initialEntries={[path]} future={ROUTER_FUTURE}>
      <AuthProvider>
        <App />
      </AuthProvider>
    </MemoryRouter>,
  );
  const user = userEvent.setup();
  await user.type(screen.getByLabelText('Email'), 'officer@campus.edu.tr');
  await user.type(screen.getByLabelText('Password'), 'secret123');
  await user.click(screen.getByRole('button', { name: 'Sign in' }));
  return user;
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

describe('US-43 maintenance screens', () => {
  it('AC1: shows the alert indicator, the sidebar badge and the alert list after sign-in', async () => {
    fakeBackend();
    await signInAt('/login');

    expect(await screen.findByRole('link', { name: 'Open alerts 2' })).toHaveAttribute('href', '/maintenance/alerts');
    const nav = screen.getByRole('navigation', { name: 'Main' });
    expect(within(nav).getByRole('link', { name: /Alerts\s*2 open/ })).toBeInTheDocument();

    const rows = await screen.findAllByTestId('alert-row');
    expect(rows).toHaveLength(2);
    expect(within(rows[0]!).getByText('06 FS 102')).toBeInTheDocument();
    expect(within(rows[0]!).getByText('Due')).toBeInTheDocument();
    expect(within(rows[0]!).getByText(/10,000 km service is due/)).toBeInTheDocument();
    expect(within(rows[0]!).getByText('at 60,020 km')).toBeInTheDocument();
    expect(screen.getByText('1 due · 1 due soon')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Open (2)' })).toHaveAttribute('aria-pressed', 'true');
  });

  it('AC2: recording the service resolves the alert and the vehicle becomes AVAILABLE', async () => {
    const backend = fakeBackend();
    const user = await signInAt('/login');

    await user.click(await screen.findByRole('link', { name: 'Record service for 06 FS 102' }));
    expect(await screen.findByRole('heading', { name: 'Record service', level: 1 })).toBeInTheDocument();
    expect(await screen.findByLabelText('Odometer (km)')).toHaveValue('60020');
    expect(screen.getByLabelText('Vehicle')).toHaveValue('v102');
    expect(screen.getByRole('checkbox', { name: /Oil change/ })).toBeChecked();
    expect(screen.queryByRole('checkbox', { name: /Old rule/ })).not.toBeInTheDocument();
    expect(within(screen.getByTestId('linked-alert')).getByText('06 FS 102')).toBeInTheDocument();

    await user.clear(screen.getByLabelText('Odometer (km)'));
    await user.type(screen.getByLabelText('Odometer (km)'), '60025');
    await user.type(screen.getByLabelText('Notes (optional)'), 'Oil and filter changed.');
    await user.click(screen.getByRole('button', { name: 'Save service record' }));

    expect(await screen.findByText(sentence('06 FS 102 is available again. 1 alert was resolved.'))).toBeInTheDocument();
    expect(screen.getByText('Available')).toBeInTheDocument();
    expect(backend.recordBody()).toMatchObject({ vehicleId: 'v102', ruleCodes: ['OIL_CHANGE'], odometerKm: 60025, notes: 'Oil and filter changed.' });
    expect(await screen.findByRole('link', { name: 'Open alerts 1' })).toBeInTheDocument();

    await user.click(screen.getByRole('link', { name: 'Back to alerts' }));
    const rows = await screen.findAllByTestId('alert-row');
    expect(rows).toHaveLength(1);
    expect(screen.queryByText('06 FS 102')).not.toBeInTheDocument();
  });

  it('checks the service form before sending', async () => {
    const backend = fakeBackend();
    const user = await signInAt('/login');
    await user.click(await screen.findByRole('link', { name: 'Record service' }));
    await screen.findByRole('option', { name: /06 FS 102/ });

    await user.click(screen.getByRole('button', { name: 'Save service record' }));
    expect(screen.getByText('Choose the vehicle.')).toBeInTheDocument();
    expect(screen.getByText('Tick at least one serviced rule.')).toBeInTheDocument();
    expect(backend.fetchMock.mock.calls.some(([r]) => r.method === 'POST' && r.url.endsWith('/maintenance/records'))).toBe(false);
  });

  it('shows the server problem when the mileage is too low', async () => {
    fakeBackend(OFFICER, {
      'POST /maintenance/records': () =>
        json({ title: 'Invalid mileage', status: 422, code: 'ODOMETER_DECREASED', detail: "The maintenance mileage cannot be lower than the vehicle's recorded mileage." }, 422),
    });
    const user = await signInAt('/login');
    await user.click(await screen.findByRole('link', { name: 'Record service for 06 FS 102' }));
    await screen.findByDisplayValue('60020');
    await user.click(screen.getByRole('button', { name: 'Save service record' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid mileage');
  });

  it('shows resolved alerts on the second tab', async () => {
    fakeBackend();
    const user = await signInAt('/login');
    await screen.findAllByTestId('alert-row');
    await user.click(screen.getByRole('button', { name: 'Resolved' }));
    const rows = await screen.findAllByTestId('alert-row');
    expect(rows).toHaveLength(1);
    expect(screen.queryByRole('columnheader', { name: 'Action' })).not.toBeInTheDocument();
  });

  it('shows the indicator to the fleet manager without a record button link target', async () => {
    fakeBackend(MANAGER);
    await signInAt('/login');
    expect(await screen.findByRole('status', { name: 'Open alerts 2' })).toBeInTheDocument();
  });

  it('polls the open-alert count every 60 seconds', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const { fetchMock } = fakeBackend();
    function Count() {
      const { count } = useOpenAlerts();
      return <p>count {String(count)}</p>;
    }
    render(
      <OpenAlertsProvider role="MAINTENANCE_OFFICER">
        <Count />
      </OpenAlertsProvider>,
    );
    expect(await screen.findByText('count 2')).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const url = new URL(fetchMock.mock.calls[0]![0].url);
    expect(Object.fromEntries(url.searchParams)).toEqual({ status: 'OPEN', size: '1' });

    await act(async () => {
      await vi.advanceTimersByTimeAsync(ALERT_POLL_MS);
    });
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it('does not poll for staff', () => {
    const { fetchMock } = fakeBackend();
    render(
      <OpenAlertsProvider role="STAFF">
        <p>staff</p>
      </OpenAlertsProvider>,
    );
    expect(fetchMock).not.toHaveBeenCalled();
  });
});

describe('Maintenance calendar (M3)', () => {
  function renderCalendar(entries: unknown[]) {
    const fetchMock = vi.fn<(request: Request) => Promise<Response>>(async () => json(entries));
    vi.stubGlobal('fetch', fetchMock);
    render(
      <MemoryRouter future={ROUTER_FUTURE}>
        <Routes>
          <Route path="*" element={<MaintenanceCalendarPage />} />
        </Routes>
      </MemoryRouter>,
    );
    return fetchMock;
  }

  it('shows the month with its expected services and asks for the month range', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true, now: new Date('2026-11-22T10:00:00+03:00') });
    const fetchMock = renderCalendar([
      { vehicleId: 'v101', plate: '06 FS 101', ruleCode: 'OIL_CHANGE', expectedDate: '2026-11-26', estimated: true, status: 'DUE_SOON' },
      { vehicleId: 'v102', plate: '06 FS 102', ruleCode: 'INSPECTION', expectedDate: '2026-11-03', estimated: false, status: 'OK' },
    ]);

    expect(await screen.findByRole('heading', { name: 'November 2026' })).toBeInTheDocument();
    const entries = await screen.findAllByTestId('calendar-entry');
    expect(entries).toHaveLength(2);
    expect(screen.getByRole('cell', { current: 'date' })).toHaveTextContent('22');
    // Only services from today on are "upcoming".
    const upcoming = within(screen.getByRole('heading', { name: 'Upcoming' }).parentElement!);
    expect(upcoming.getByText('Oil change · 26 Nov 2026')).toBeInTheDocument();
    expect(upcoming.getByText('Estimated from mileage')).toBeInTheDocument();
    expect(upcoming.queryByText(/Inspection/)).not.toBeInTheDocument();

    const url = new URL(fetchMock.mock.calls[0]![0].url);
    expect(Object.fromEntries(url.searchParams)).toEqual({ from: '2026-11-01', to: '2026-11-30' });

    await userEvent.setup({ advanceTimers: vi.advanceTimersByTime }).click(screen.getByRole('button', { name: 'Next month' }));
    expect(await screen.findByRole('heading', { name: 'December 2026' })).toBeInTheDocument();
    expect(new URL(fetchMock.mock.calls.at(-1)![0].url).searchParams.get('from')).toBe('2026-12-01');
  });

  it('says when no service is expected', async () => {
    renderCalendar([]);
    expect(await screen.findByText(/No service is expected in/)).toBeInTheDocument();
  });
});

describe('maintenance helpers', () => {
  it('builds a Monday-first month grid', () => {
    const weeks = monthGrid({ year: 2026, month: 10 }); // November 2026 starts on a Sunday
    expect(weeks).toHaveLength(6);
    expect(weeks[0]![0]).toMatchObject({ date: '2026-10-26', inMonth: false });
    expect(weeks[0]![6]).toMatchObject({ date: '2026-11-01', inMonth: true, weekend: true });
    // December 2026 needs five weeks; the sixth keeps the calendar from changing its height.
    expect(monthGrid({ year: 2026, month: 11 })).toHaveLength(6);
    expect(monthRange({ year: 2026, month: 1 })).toEqual({ from: '2026-02-01', to: '2026-02-28' });
    expect(shiftMonth({ year: 2026, month: 11 }, 1)).toEqual({ year: 2027, month: 0 });
    expect(formatDay('2026-11-26')).toBe('26 Nov 2026');
  });

  it('links an alert to the service form and validates the form', () => {
    expect(recordServiceLink(DUE)).toBe('/maintenance/records/new?vehicleId=v102&rule=OIL_CHANGE&alert=a1');
    const form = { vehicleId: 'v102', ruleCodes: ['OIL_CHANGE'], odometerKm: '60025', performedAt: '2026-11-14', cost: '', workshop: '', notes: '' };
    expect(validateService(form, { odometerKm: 60020 }, '2026-11-20')).toEqual({});
    expect(validateService({ ...form, odometerKm: '59000' }, { odometerKm: 60020 }, '2026-11-20').odometerKm).toBe('The odometer cannot be lower than 60,020 km.');
    expect(validateService({ ...form, performedAt: '2026-12-01' }, undefined, '2026-11-20').performedAt).toBe('The service date cannot be in the future.');
    expect(validateService({ ...form, cost: '-5' }, undefined, '2026-11-20').cost).toBe('Enter a cost of 0 or more.');
  });
});

describe('RecordServicePage on its own', () => {
  it('falls back to the vehicle maintenance status when the rule list is not available', async () => {
    fakeBackend(OFFICER, {
      'GET /maintenance/rules': () => json({ title: 'Not found', status: 404, detail: 'Not Found' }, 404),
      'GET /vehicles/v102/maintenance-status': () =>
        json({
          vehicleId: 'v102',
          plate: '06 FS 102',
          odometerKm: 60020,
          overallStatus: 'DUE',
          evaluations: [
            { ruleCode: 'OIL_CHANGE', ruleName: 'Periodic oil service', status: 'DUE' },
            { ruleCode: 'TIRE_LIFE', ruleName: 'Tyre life', status: 'OK' },
          ],
        }),
    });
    render(
      <MemoryRouter initialEntries={['/maintenance/records/new?vehicleId=v102&rule=OIL_CHANGE&alert=a1']} future={ROUTER_FUTURE}>
        <Routes>
          <Route path="/maintenance/records/new" element={<RecordServicePage />} />
        </Routes>
      </MemoryRouter>,
    );
    expect(await screen.findByRole('checkbox', { name: /Oil change/ })).toBeChecked();
    expect(screen.getByRole('checkbox', { name: /Tyre life/ })).not.toBeChecked();
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });


  it('reports when the vehicles cannot be loaded', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => Promise.reject(new TypeError('fetch failed'))));
    render(
      <MemoryRouter future={ROUTER_FUTURE}>
        <RecordServicePage />
      </MemoryRouter>,
    );
    expect(await screen.findByRole('alert')).toHaveTextContent('Server not reachable');
  });
});
