import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { ROUTER_FUTURE } from '../App';
import { canAccess } from '../navigation/nav';
import { FuelHistoryPage } from './FuelHistoryPage';
import { presets } from './reports';

const VEHICLES = ['101', '102'].map((n) => ({ id: `v${n}`, plate: `06 FS ${n}`, type: 'MINIBUS', seatCount: 9, fuelType: 'DIESEL', tankCapacityLiters: 90, requiredLicenseClass: 'D1', odometerKm: 60020, status: 'AVAILABLE', maintenance: { overallStatus: 'OK' } }));
const SPIKE = { receiptId: 'r2', vehicleId: 'v102', plate: '06 FS 102', type: 'CONSUMPTION_SPIKE', measuredLPer100Km: 14.6, baselineLPer100Km: 10.8, deviationPercent: 35.2, detectedAt: '2026-12-12T11:20:00Z' };
const OUTSIDE = { receiptId: 'r3', vehicleId: 'v101', plate: '06 FS 101', type: 'OUTSIDE_RESERVATION', detectedAt: '2026-12-10T08:00:00Z' };
const receipt = (id: string, overrides: object = {}) => ({ id, vehicleId: 'v102', liters: 48.5, totalPrice: 2134, unitPrice: 44, odometerKm: 59880, fullTank: true, station: 'Konya ring road', filledAt: '2026-11-13T09:10:00Z', recordedBy: { id: 'u1', fullName: 'Elif Demir' }, anomaly: null, ...overrides });
const RECEIPTS = [receipt('r2', { filledAt: '2026-12-12T11:20:00Z', odometerKm: 60212, anomaly: SPIKE }), receipt('r1', { fullTank: false, station: null })];

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': status >= 400 ? 'application/problem+json' : 'application/json' } });
}

function stub(overrides: Record<string, () => Response> = {}) {
  const routes: Record<string, () => Response> = {
    '/vehicles': () => json({ content: VEHICLES, page: { page: 0, size: 100, totalElements: 2, totalPages: 1 } }),
    '/fuel/anomalies': () => json([SPIKE, OUTSIDE]),
    '/vehicles/v102/fuel-receipts': () => json(RECEIPTS),
    '/vehicles/v102/consumption': () => json({ vehicleId: 'v102', totalLiters: 97, totalKm: 800, averageLPer100Km: 12.13, baselineLPer100Km: 10.8, segments: [] }),
    '/vehicles/v101/fuel-receipts': () => json([]),
    '/vehicles/v101/consumption': () => json({ vehicleId: 'v101', totalLiters: 0, totalKm: 0, averageLPer100Km: null, baselineLPer100Km: null, segments: [] }),
    ...overrides,
  };
  const fetchMock = vi.fn(async (request: Request) => routes[new URL(request.url).pathname.replace('/api/v1', '')]!());
  vi.stubGlobal('fetch', fetchMock);
  return (path: string) => Object.fromEntries(new URL(fetchMock.mock.calls.map(([r]) => r).filter((r) => new URL(r.url).pathname === `/api/v1${path}`).at(-1)!.url).searchParams);
}

function renderPage(search = '?from=2026-11-01&to=2026-12-22') {
  render(
    <MemoryRouter initialEntries={[`/fuel-history${search}`]} future={ROUTER_FUTURE}>
      <FuelHistoryPage />
    </MemoryRouter>,
  );
}

afterEach(() => vi.unstubAllGlobals());

describe('FuelHistoryPage (US-44)', () => {
  it('AC2: marks the flagged receipt with its type and reason, and only that one', async () => {
    const lastQuery = stub();
    renderPage();
    await userEvent.selectOptions(await screen.findByLabelText('Vehicle'), 'v102');

    const table = await screen.findByRole('table', { name: 'Fuel receipts of 06 FS 102, newest first' });
    const [, flagged, normal] = within(table).getAllByRole('row');
    expect(flagged).toHaveAttribute('data-anomaly', 'CONSUMPTION_SPIKE');
    expect(flagged).toHaveTextContent('14.6 L/100 km against an average of 10.8 L/100 km (+35.2%).');
    expect(flagged).toHaveTextContent('12 Dec 2026, 14:20');
    expect(flagged).toHaveTextContent('Konya ring road · Elif Demir');
    expect(normal).not.toHaveAttribute('data-anomaly');
    expect(normal).toHaveTextContent('No anomaly');
    expect(normal).toHaveTextContent('Partial');
    expect(await screen.findByText('12.13 L/100 km')).toBeInTheDocument();
    expect(lastQuery('/vehicles/v102/fuel-receipts')).toEqual({ from: '2026-11-01', to: '2026-12-22' });
  });

  it('lists the flagged receipts of the fleet and opens the vehicle from there', async () => {
    stub();
    renderPage();
    const flagged = await screen.findByRole('region', { name: 'Flagged receipts' });
    expect(await within(flagged).findAllByRole('listitem')).toHaveLength(2);
    expect(within(flagged).getByText('This receipt is not inside any reservation of the vehicle.')).toBeInTheDocument();
    await userEvent.click(within(flagged).getByRole('link', { name: '06 FS 101' }));
    expect(await screen.findByRole('heading', { name: 'History · 06 FS 101' })).toBeInTheDocument();
    expect(await screen.findByText('No fuel receipts in this period.')).toBeInTheDocument();
    expect(await screen.findByText(/needs two full-tank receipts/)).toBeInTheDocument();
  });

  it('keeps the vehicle when the period changes', async () => {
    const lastQuery = stub();
    renderPage('?from=2026-11-01&to=2026-12-22&vehicleId=v102');
    await screen.findByRole('table');
    await userEvent.click(screen.getByRole('button', { name: 'Last month' }));
    await waitFor(() => expect(lastQuery('/vehicles/v102/fuel-receipts')).toEqual(presets()[1]!.period));
    expect(await screen.findByLabelText('Vehicle')).toHaveValue('v102');
  });

  it('shows server problems, and keeps the list when only the consumption fails', async () => {
    const problem = () => json({ title: 'Validation failed', status: 400, code: 'VALIDATION_ERROR', detail: 'The period may be at most 366 days.' }, 400);
    stub({ '/fuel/anomalies': problem, '/vehicles/v102/consumption': problem });
    renderPage('?from=2026-11-01&to=2026-12-22&vehicleId=v102');
    expect(await screen.findByRole('table')).toBeInTheDocument();
    expect(screen.getAllByRole('alert')).toHaveLength(1);
    expect(screen.getByRole('alert')).toHaveTextContent('The period may be at most 366 days.');
  });

  it('is a page of the fleet manager only', () => {
    expect(canAccess('FLEET_MANAGER', '/fuel-history')).toBe(true);
    expect(canAccess('STAFF', '/fuel-history')).toBe(false);
  });
});
