import { act, render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes, useLocation } from 'react-router-dom';
import { App, ROUTER_FUTURE } from '../App';
import { AuthProvider } from '../auth/AuthContext';
import { ALERT_POLL_MS } from '../maintenance/openAlerts';
import { OpenAlertsProvider } from '../maintenance/OpenAlertsProvider';
import { DashboardPage } from './DashboardPage';
import { CarbonReportPage, CostReportPage, UtilizationReportPage } from './ReportPages';
import { csvFileName, periodFromQuery, periodText, perKm, presets, validatePeriod } from './reports';

const PERIOD = { from: '2026-11-01', to: '2026-11-30' };
const QUERY = '?from=2026-11-01&to=2026-11-30';

// The values of 06 FS 102 are the CSV examples of docs/openapi.yaml.
const COST = {
  period: PERIOD,
  currency: 'TRY',
  totalCost: 7294,
  items: [
    { vehicleId: 'v2', plate: '06 FS 102', km: 570, fuelCost: 2134, expenseCost: 310, maintenanceCost: 4850, totalCost: 7294, costPerKm: 12.8 },
    { vehicleId: 'v1', plate: '06 FS 101', km: 0, fuelCost: 0, expenseCost: 0, maintenanceCost: 0, totalCost: 0, costPerKm: null },
  ],
};
const CARBON = {
  period: PERIOD,
  totalKgCo2: 129.98,
  emissionFactors: { GASOLINE: 2.31, DIESEL: 2.68, HYBRID: 2.31, ELECTRIC: 0 },
  rideSharingSavedKgCo2: 80.4,
  items: [
    { vehicleId: 'v2', plate: '06 FS 102', fuelType: 'DIESEL', liters: 48.5, km: 570, kgCo2: 129.98, gCo2PerKm: 228.04 },
    { vehicleId: 'v1', plate: '06 FS 101', fuelType: 'DIESEL', liters: 0, km: 0, kgCo2: 0, gCo2PerKm: null },
  ],
};
const UTILIZATION = {
  period: PERIOD,
  workingHoursPerDay: 9,
  fleetUtilizationPercent: 9.3,
  items: [
    { vehicleId: 'v1', plate: '06 FS 101', reservedHours: 0, availableHours: 189, utilizationPercent: 0 },
    { vehicleId: 'v2', plate: '06 FS 102', reservedHours: 35, availableHours: 189, utilizationPercent: 18.5 },
  ],
};
const SUMMARY = {
  period: PERIOD,
  totalVehicles: 3,
  vehiclesByStatus: { AVAILABLE: 2, IN_USE: 0, IN_MAINTENANCE: 1, OUT_OF_SERVICE: 0 },
  activeReservations: 1,
  openMaintenanceAlerts: 4,
  totalCost: 7294,
  totalKgCo2: 129.98,
  fleetUtilizationPercent: 9.3,
  sharedRides: 1,
  savedKm: 570,
};
const ALERTS = {
  content: [{ id: 'a1', vehicleId: 'v1', plate: '06 FS 101', ruleCode: 'OIL_CHANGE', level: 'DUE_SOON', message: 'Oil change due in 100 km.', odometerKmAtAlert: 39900, status: 'OPEN', createdAt: '2026-11-13T15:40:00Z' }],
  page: { page: 0, size: 3, totalElements: 4, totalPages: 2 },
};

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': status >= 400 ? 'application/problem+json' : 'application/json' } });
}

const FORBIDDEN = { type: 'about:blank', title: 'Forbidden', status: 403, code: 'FORBIDDEN', detail: 'Your role cannot open this report.' };

function stubApi(overrides: Record<string, (request: Request) => Response | Promise<Response>> = {}) {
  const routes: Record<string, (request: Request) => Response | Promise<Response>> = {
    '/reports/summary': () => json(SUMMARY),
    '/reports/cost': () => json(COST),
    '/reports/carbon': () => json(CARBON),
    '/reports/utilization': () => json(UTILIZATION),
    '/maintenance/alerts': () => json(ALERTS),
    ...overrides,
  };
  const fetchMock = vi.fn(async (request: Request) => routes[new URL(request.url).pathname.replace('/api/v1', '')]!(request));
  vi.stubGlobal('fetch', fetchMock);
  const calls = (path: string) => fetchMock.mock.calls.map(([r]) => r).filter((r) => new URL(r.url).pathname === `/api/v1${path}`);
  return { calls, lastQuery: (path: string) => Object.fromEntries(new URL(calls(path).at(-1)!.url).searchParams) };
}

function Location() {
  const { pathname, search } = useLocation();
  return <p data-testid="location">{pathname + search}</p>;
}

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]} future={ROUTER_FUTURE}>
      <Location />
      <Routes>
        <Route path="/dashboard" element={<DashboardPage />} />
        <Route path="/reports/cost" element={<CostReportPage />} />
        <Route path="/reports/carbon" element={<CarbonReportPage />} />
        <Route path="/reports/utilization" element={<UtilizationReportPage />} />
      </Routes>
    </MemoryRouter>,
  );
}

const tile = (label: string) => screen.getAllByTestId('stat-tile').find((t) => within(t).queryByText(label))!;
const cells = (row: HTMLElement) => within(row).getAllByRole('cell').map((c) => c.textContent);

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe('Reports dashboard (US-45)', () => {
  it('AC1: shows summary, cost, carbon and utilisation of the selected period', async () => {
    const server = stubApi();
    renderAt(`/dashboard${QUERY}`);

    expect(await screen.findByText('7,294.00 TRY')).toBeInTheDocument();
    expect(tile('Vehicles')).toHaveTextContent('3');
    expect(tile('Vehicles')).toHaveTextContent('1 active reservation');
    expect(tile('Carbon footprint')).toHaveTextContent('129.98 kg');
    expect(tile('Utilisation')).toHaveTextContent('9.3%');
    expect(tile('Open alerts')).toHaveTextContent('4');
    expect(tile('Shared rides')).toHaveTextContent('570 km saved by ride sharing');
    expect(screen.getByText('1 Nov 2026 – 30 Nov 2026')).toBeInTheDocument();
    expect(server.lastQuery('/reports/summary')).toEqual(PERIOD);
    expect(server.lastQuery('/reports/utilization')).toEqual(PERIOD);
  });

  it('lists vehicles by status, utilisation (highest first) and the open alerts', async () => {
    stubApi();
    renderAt(`/dashboard${QUERY}`);
    const status = within(await screen.findByRole('region', { name: 'Vehicles by status' })).getAllByRole('listitem');
    expect(status.map((li) => li.textContent)).toEqual(['Available2', 'In use0', 'In maintenance1', 'Out of service0']);

    const use = screen.getByRole('region', { name: 'Utilisation by vehicle' });
    await within(use).findByText('06 FS 102');
    expect(within(use).getAllByRole('listitem').map((li) => li.textContent)).toEqual(['06 FS 10218.5% · 35.0 of 189.0 h', '06 FS 1010.0% · 0.0 of 189.0 h']);
    expect(within(use).getAllByTestId('percent-bar')[0]).toHaveStyle({ width: '18.5%' });

    const attention = screen.getByRole('region', { name: 'Needs attention' });
    expect(await within(attention).findByText('Oil change due in 100 km.')).toBeInTheDocument();
    expect(within(attention).getByText('and 3 more')).toBeInTheDocument();
    expect(within(attention).getByRole('link', { name: 'Open reports' })).toHaveAttribute('href', `/reports/cost${QUERY}`);
  });

  it('keeps the other cards when one report fails', async () => {
    stubApi({ '/reports/summary': () => json(FORBIDDEN, 403) });
    renderAt(`/dashboard${QUERY}`);
    expect(await screen.findByRole('alert')).toHaveTextContent('Your role cannot open this report.');
    expect(await screen.findByText('06 FS 102')).toBeInTheDocument();
  });

  it('reloads for a preset and for typed dates, and refuses an end before the start', async () => {
    const server = stubApi();
    renderAt(`/dashboard${QUERY}`);
    await screen.findByText('7,294.00 TRY');

    const from = screen.getByLabelText('From');
    await userEvent.clear(from);
    await userEvent.type(from, '2026-12-05');
    await userEvent.click(screen.getByRole('button', { name: 'Apply' }));
    expect(screen.getByText('The end date cannot be before the start date.')).toBeInTheDocument();
    expect(server.calls('/reports/summary')).toHaveLength(1);

    const to = screen.getByLabelText('To');
    await userEvent.clear(to);
    await userEvent.type(to, '2026-12-06');
    await userEvent.click(screen.getByRole('button', { name: 'Apply' }));
    await waitFor(() => expect(server.lastQuery('/reports/summary')).toEqual({ from: '2026-12-05', to: '2026-12-06' }));

    await userEvent.click(screen.getByRole('button', { name: 'Last month' }));
    await waitFor(() => expect(server.lastQuery('/reports/summary')).toEqual(presets()[1]!.period));
    expect(screen.getByRole('button', { name: 'Last month' })).toHaveAttribute('aria-pressed', 'true');
  });

  it('renews the alerts and the summary with every poll of the alert count, and keeps them when a poll fails', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      let phase: 'before' | 'after' | 'offline' = 'before';
      const none = { content: [], page: { page: 0, size: 3, totalElements: 0, totalPages: 0 } };
      const answer = (before: unknown, after: unknown) => () => (phase === 'offline' ? json(FORBIDDEN, 403) : json(phase === 'before' ? before : after));
      const server = stubApi({
        '/maintenance/alerts': answer(none, ALERTS),
        '/reports/summary': answer({ ...SUMMARY, openMaintenanceAlerts: 0 }, SUMMARY),
      });
      render(
        <MemoryRouter initialEntries={[`/dashboard${QUERY}`]} future={ROUTER_FUTURE}>
          <OpenAlertsProvider role="FLEET_MANAGER">
            <DashboardPage />
          </OpenAlertsProvider>
        </MemoryRouter>,
      );
      expect(await screen.findByText('No open maintenance alerts.')).toBeInTheDocument();
      await waitFor(() => expect(tile('Open alerts')).toHaveTextContent('0'));
      expect(server.calls('/reports/summary')).toHaveLength(1);

      phase = 'after';
      await act(() => vi.advanceTimersByTimeAsync(ALERT_POLL_MS));
      expect(await screen.findByText('Oil change due in 100 km.')).toBeInTheDocument();
      await waitFor(() => expect(tile('Open alerts')).toHaveTextContent('4'));
      expect(server.lastQuery('/reports/summary')).toEqual(PERIOD);

      phase = 'offline';
      await act(() => vi.advanceTimersByTimeAsync(ALERT_POLL_MS));
      expect(screen.getByText('Oil change due in 100 km.')).toBeInTheDocument();
      expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    } finally {
      vi.useRealTimers();
    }
  });

  it('AC2: a staff member who opens the dashboard URL is kept out and no report is requested', async () => {
    const server = stubApi({
      '/auth/login': () => json({ accessToken: 't', tokenType: 'Bearer', expiresIn: 3600, user: { id: 'u1', email: 'e@campus.edu.tr', fullName: 'Elif Demir', role: 'STAFF' } }),
      '/locations': () => json([]),
    });
    render(
      <MemoryRouter initialEntries={['/dashboard']} future={ROUTER_FUTURE}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>,
    );
    await userEvent.type(screen.getByLabelText('Email'), 'e@campus.edu.tr');
    await userEvent.type(screen.getByLabelText('Password'), 'secret123');
    await userEvent.click(screen.getByRole('button', { name: 'Sign in' }));
    expect(await screen.findByRole('heading', { name: 'New trip request' })).toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: 'Fleet overview' })).not.toBeInTheDocument();
    expect(server.calls('/reports/summary')).toHaveLength(0);
  });
});

describe('Report pages (US-45)', () => {
  it('cost: one row per vehicle, a total row and a dash without distance', async () => {
    stubApi();
    renderAt(`/reports/cost${QUERY}`);
    const table = await screen.findByRole('table', { name: 'Cost per vehicle' });
    expect(cells(within(table).getByRole('row', { name: /06 FS 102/ }))).toEqual(['570', '2,134.00', '310.00', '4,850.00', '7,294.00', '12.80']);
    expect(cells(within(table).getByRole('row', { name: /06 FS 101/ })).at(-1)).toBe('—');
    expect(cells(within(table).getByRole('row', { name: /Total \(TRY\)/ }))).toEqual(['570', '2,134.00', '310.00', '4,850.00', '7,294.00', '12.80']);
    expect(tile('Cost per km')).toHaveTextContent('12.80 TRY');
    expect(tile('Distance')).toHaveTextContent('1 vehicle with trips');
  });

  it('carbon: emissions, ride-sharing saving and the emission factors', async () => {
    stubApi();
    renderAt(`/reports/carbon${QUERY}`);
    const table = await screen.findByRole('table', { name: 'Carbon footprint per vehicle' });
    expect(cells(within(table).getByRole('row', { name: /06 FS 102/ }))).toEqual(['Diesel', '48.50', '570', '129.98', '228.04']);
    expect(tile('Saved by ride sharing')).toHaveTextContent('80.40 kg CO₂');
    expect(screen.getByText(/Diesel 2\.68/)).toBeInTheDocument();
  });

  it('utilisation: hours, percentage and the working-hours rule', async () => {
    stubApi();
    renderAt(`/reports/utilization${QUERY}`);
    const table = await screen.findByRole('table', { name: 'Utilisation per vehicle' });
    expect(cells(within(table).getByRole('row', { name: /06 FS 102/ })).slice(0, 3)).toEqual(['35.0', '189.0', '18.5%']);
    expect(tile('Fleet utilisation')).toHaveTextContent('9.3%');
    expect(screen.getByText(/9 hours a day/)).toBeInTheDocument();
  });

  it('keeps the period when the tab changes', async () => {
    const server = stubApi();
    renderAt(`/reports/cost${QUERY}`);
    await userEvent.click(screen.getByRole('link', { name: 'Carbon footprint' }));
    expect(await screen.findByRole('table', { name: 'Carbon footprint per vehicle' })).toBeInTheDocument();
    expect(screen.getByTestId('location')).toHaveTextContent(`/reports/carbon${QUERY}`);
    expect(server.lastQuery('/reports/carbon')).toEqual(PERIOD);
  });

  it('works without vehicles or distance', async () => {
    stubApi({ '/reports/cost': () => json({ ...COST, totalCost: 0, items: [] }) });
    renderAt(`/reports/cost${QUERY}`);
    expect(await screen.findByText('There are no vehicles to report for this period.')).toBeInTheDocument();
    expect(tile('Cost per km')).toHaveTextContent('—');
  });

  it('shows a connection error', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => Promise.reject(new TypeError('fetch failed'))));
    renderAt(`/reports/carbon${QUERY}`);
    expect(await screen.findByRole('alert')).toHaveTextContent('Server not reachable');
  });
});

describe('Export CSV (US-37, ADR-006)', () => {
  const wantsCsv = (request: Request) => request.headers.get('Accept') === 'text/csv';

  it('asks the server for text/csv and saves the file under the server name', async () => {
    const server = stubApi({
      '/reports/cost': (request) =>
        wantsCsv(request)
          ? new Response('plate,km\n06 FS 102,570\n', { headers: { 'Content-Type': 'text/csv; charset=utf-8', 'Content-Disposition': 'attachment; filename="fleetsync-cost-2026-11-01_2026-11-30.csv"' } })
          : json(COST),
    });
    const createObjectURL = vi.fn(() => 'blob:report');
    vi.stubGlobal('URL', Object.assign(URL, { createObjectURL, revokeObjectURL: vi.fn() }));
    const saved: string[] = [];
    vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (this: HTMLAnchorElement) {
      saved.push(this.download);
    });
    renderAt(`/reports/cost${QUERY}`);
    await screen.findByRole('table');
    await userEvent.click(screen.getByRole('button', { name: 'Export CSV' }));
    await waitFor(() => expect(saved).toEqual(['fleetsync-cost-2026-11-01_2026-11-30.csv']));
    expect(server.calls('/reports/cost').filter(wantsCsv)).toHaveLength(1);
    expect(server.lastQuery('/reports/cost')).toEqual(PERIOD);
  });

  it('saves nothing when the server refuses or answers with something else than CSV', async () => {
    const click = vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(() => undefined);
    let answer = () => json(FORBIDDEN, 403);
    stubApi({ '/reports/cost': (request) => (wantsCsv(request) ? answer() : json(COST)) });
    renderAt(`/reports/cost${QUERY}`);
    await screen.findByRole('table');
    await userEvent.click(screen.getByRole('button', { name: 'Export CSV' }));
    expect(await screen.findByRole('alert')).toHaveTextContent(/Forbidden|could not be downloaded/);

    answer = () => json(COST);
    await userEvent.click(screen.getByRole('button', { name: 'Export CSV' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('The CSV file could not be downloaded.');
    expect(click).not.toHaveBeenCalled();
  });
});

describe('report helpers', () => {
  it('builds the presets, also across a year change', () => {
    expect(presets('2027-01-10').map((p) => p.period)).toEqual([
      { from: '2027-01-01', to: '2027-01-10' },
      { from: '2026-12-01', to: '2026-12-31' },
      { from: '2026-12-12', to: '2027-01-10' },
    ]);
  });

  it('falls back to this month when the URL has no valid period', () => {
    const month = { from: '2026-12-01', to: '2026-12-22' };
    expect(periodFromQuery(new URLSearchParams(QUERY), '2026-12-22')).toEqual(PERIOD);
    for (const bad of ['', '?from=2026-11-01', '?from=2026-02-31&to=2026-03-01', '?from=2026-11-30&to=2026-11-01']) {
      expect(periodFromQuery(new URLSearchParams(bad), '2026-12-22')).toEqual(month);
    }
  });

  it('validates, formats and names', () => {
    expect(validatePeriod({ from: '', to: '' })).toEqual({ from: 'Enter the start date.', to: 'Enter the end date.' });
    expect(periodText({ from: '2026-11-01', to: '2026-11-01' })).toBe('1 Nov 2026');
    expect(perKm(100, 0)).toBeNull();
    expect(csvFileName(null, 'carbon', PERIOD)).toBe('fleetsync-carbon-2026-11-01_2026-11-30.csv');
  });
});
