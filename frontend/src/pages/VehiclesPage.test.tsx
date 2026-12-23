import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { VehiclesPage } from './VehiclesPage';
import { maintenanceDetail, type Vehicle } from './vehicles';

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': status >= 400 ? 'application/problem+json' : 'application/json' },
  });
}

function vehicle(plate: string, overrides: Partial<Vehicle> = {}): Vehicle {
  return {
    id: plate,
    plate,
    type: 'MINIBUS',
    seatCount: 9,
    fuelType: 'DIESEL',
    tankCapacityLiters: 90,
    requiredLicenseClass: 'B',
    odometerKm: 60020,
    status: 'AVAILABLE',
    maintenance: { overallStatus: 'OK', nextRuleCode: 'OIL_CHANGE', remainingKm: 10000, remainingDays: null },
    ...overrides,
  } as Vehicle;
}

const FLEET = [
  vehicle('06 FS 101', {
    odometerKm: 39900,
    maintenance: { overallStatus: 'DUE_SOON', nextRuleCode: 'OIL_CHANGE', remainingKm: 100, remainingDays: null },
  }),
  vehicle('06 FS 102'),
  vehicle('06 FS 103', {
    type: 'SEDAN',
    seatCount: 5,
    status: 'IN_MAINTENANCE',
    maintenance: { overallStatus: 'DUE', nextRuleCode: 'INSPECTION', remainingKm: -350, remainingDays: null },
  }),
];

function stubVehicles(content: Vehicle[], totalElements = content.length) {
  const fetchMock = vi.fn<(request: Request) => Promise<Response>>(async () => json({ content, page: { page: 0, size: 100, totalElements, totalPages: 1 } }));
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

afterEach(() => vi.unstubAllGlobals());

describe('VehiclesPage (US-39)', () => {
  it('AC1: each card shows plate, status, odometer and remaining km to the next service', async () => {
    const fetchMock = stubVehicles(FLEET);
    render(<VehiclesPage />, { wrapper: MemoryRouter });

    const cards = await screen.findAllByTestId('vehicle-card');
    expect(cards).toHaveLength(3);
    const first = within(cards[0]);
    expect(first.getByRole('heading', { name: '06 FS 101' })).toBeInTheDocument();
    expect(first.getByText('Available')).toBeInTheDocument();
    expect(first.getByText('Odometer: 39,900 km')).toBeInTheDocument();
    expect(first.getByText('Oil change · 100 km left')).toBeInTheDocument();

    const request = fetchMock.mock.calls[0][0];
    expect(new URL(request.url).pathname).toBe('/api/v1/vehicles');
    expect(new URL(request.url).searchParams.get('size')).toBe('100');
  });

  it('AC2: DUE_SOON and DUE vehicles are highlighted, OK vehicles are not', async () => {
    stubVehicles(FLEET);
    render(<VehiclesPage />, { wrapper: MemoryRouter });

    const cards = await screen.findAllByTestId('vehicle-card');
    expect(cards.map((c) => c.dataset.attention === 'true')).toEqual([true, false, true]);
    expect(within(cards[0]).getByText('Maintenance: Due soon')).toBeInTheDocument();
    expect(within(cards[2]).getByText('Maintenance: Due')).toBeInTheDocument();
    expect(within(cards[2]).getByText('Inspection · 350 km overdue')).toBeInTheDocument();
  });

  it('filters by status and shows the count on each tab', async () => {
    stubVehicles(FLEET);
    render(<VehiclesPage />, { wrapper: MemoryRouter });
    await screen.findAllByTestId('vehicle-card');

    const tab = screen.getByRole('button', { name: 'In maintenance (1)' });
    await userEvent.click(tab);
    expect(tab).toHaveAttribute('aria-pressed', 'true');
    expect(screen.getAllByTestId('vehicle-card')).toHaveLength(1);
    expect(screen.getByRole('heading', { name: '06 FS 103' })).toBeInTheDocument();

    await userEvent.click(screen.getByRole('button', { name: 'Out of service (0)' }));
    expect(screen.getByText('No vehicles with this status.')).toBeInTheDocument();
  });

  it('says when only the first page is shown', async () => {
    stubVehicles(FLEET, 140);
    render(<VehiclesPage />, { wrapper: MemoryRouter });
    expect(await screen.findByText('Showing the first 3 of 140 vehicles.')).toBeInTheDocument();
  });

  it('shows the API problem when the list cannot be loaded', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => json({ title: 'Bad request', status: 400, detail: 'Unknown status.' }, 400)));
    render(<VehiclesPage />, { wrapper: MemoryRouter });
    expect(await screen.findByRole('alert')).toHaveTextContent('Unknown status.');
  });

  it('shows a connection error when the server is not reachable', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => Promise.reject(new TypeError('fetch failed'))));
    render(<VehiclesPage />, { wrapper: MemoryRouter });
    expect(await screen.findByRole('alert')).toHaveTextContent('Server not reachable');
  });
});

describe('maintenanceDetail', () => {
  it('writes km and days, overdue values and the no-rule case', () => {
    expect(maintenanceDetail({ overallStatus: 'OK', nextRuleCode: 'OIL_CHANGE', remainingKm: 550, remainingDays: 140 })).toBe(
      'Oil change · 550 km left · 140 days left',
    );
    expect(maintenanceDetail({ overallStatus: 'DUE', nextRuleCode: 'INSPECTION', remainingKm: null, remainingDays: -3 })).toBe(
      'Inspection · 3 days overdue',
    );
    expect(maintenanceDetail({ overallStatus: 'OK' })).toBe('No rule due soon');
  });
});
