import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { ROUTER_FUTURE } from '../App';
import { sentence } from '../test/sentence';
import { anomalyText, nowLocal, validateFuel, type FuelForm } from './fuel';
import { FuelReceiptPage } from './FuelReceiptPage';

const VEHICLE = {
  id: '0b6f1c2a-0000-4000-8000-000000000102',
  plate: '06 FS 102',
  type: 'MINIBUS',
  seatCount: 9,
  fuelType: 'DIESEL',
  tankCapacityLiters: 90,
  requiredLicenseClass: 'D1',
  odometerKm: 59450,
  status: 'AVAILABLE',
  maintenance: { overallStatus: 'OK', nextRuleCode: null, remainingKm: null, remainingDays: null },
};

const RECEIPT = {
  id: 'f1',
  vehicleId: VEHICLE.id,
  reservationId: null,
  liters: 48.5,
  totalPrice: 2134,
  unitPrice: 44,
  odometerKm: 59880,
  fullTank: true,
  station: 'Shell Eskişehir Yolu',
  filledAt: '2026-12-12T14:20:00+03:00',
  recordedBy: { id: 'u1', fullName: 'Elif Demir' },
  anomaly: null,
};

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': status >= 400 ? 'application/problem+json' : 'application/json' },
  });
}

const CONSUMPTION = { vehicleId: VEHICLE.id, totalLiters: 0, totalKm: 0, averageLPer100Km: null, baselineLPer100Km: null, segments: [] };

function stub(post: (request: Request) => Response | Promise<Response>, history: () => Response = () => json([])) {
  const fetchMock = vi.fn<(request: Request) => Promise<Response>>(async (request) => {
    const path = new URL(request.url).pathname;
    if (request.method === 'GET' && path.endsWith('/vehicles')) return json({ content: [VEHICLE], page: { page: 0, size: 100, totalElements: 1, totalPages: 1 } });
    if (request.method === 'GET' && path.endsWith(`/vehicles/${VEHICLE.id}/fuel-receipts`)) return history();
    if (request.method === 'GET' && path.endsWith(`/vehicles/${VEHICLE.id}/consumption`)) return json(CONSUMPTION);
    if (request.method === 'POST' && path.endsWith('/fuel-receipts')) return post(request);
    throw new Error(`Unexpected call ${request.method} ${path}`);
  });
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function renderPage() {
  render(
    <MemoryRouter future={ROUTER_FUTURE}>
      <FuelReceiptPage />
    </MemoryRouter>,
  );
  return userEvent.setup();
}

async function fill(user: ReturnType<typeof userEvent.setup>, liters = '48.5') {
  await user.selectOptions(await screen.findByLabelText('Vehicle'), VEHICLE.id);
  await user.type(screen.getByLabelText('Litres'), liters);
  await user.type(screen.getByLabelText('Total amount (TRY)'), '2134');
  await user.type(screen.getByLabelText('Odometer (km)'), '59880');
  await user.clear(screen.getByLabelText('Date and time'));
  await user.type(screen.getByLabelText('Date and time'), '2026-12-01T14:20');
  await user.type(screen.getByLabelText('Station (optional)'), 'Shell Eskişehir Yolu');
}

afterEach(() => vi.unstubAllGlobals());

describe('FuelReceiptPage (US-44)', () => {
  it('shows the history of the chosen vehicle next to the form', async () => {
    const fetchMock = stub(
      () => json(RECEIPT, 201),
      () => json([RECEIPT]),
    );
    const user = renderPage();
    expect(screen.getByText('Choose a vehicle to see its fuel receipts.')).toBeInTheDocument();
    await user.selectOptions(await screen.findByLabelText('Vehicle'), await screen.findByRole('option', { name: /06 FS 102/ }));
    expect(await screen.findByRole('table', { name: /Fuel receipts of 06 FS 102/ })).toHaveTextContent('Shell Eskişehir Yolu');
    expect(screen.getByText('No anomaly')).toBeInTheDocument();
    const call = fetchMock.mock.calls.map(([r]) => new URL(r.url)).find((u) => u.pathname.endsWith('/fuel-receipts'))!;
    expect(call.search).toBe('');
  });


  it('saves the receipt and shows the summary with the unit price', async () => {
    let body: unknown;
    stub(async (request) => {
      body = await request.json();
      return json(RECEIPT, 201);
    });
    const user = renderPage();
    await fill(user);
    expect(screen.getByText('Tank capacity: 90 L')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Save receipt' }));

    expect(await screen.findByRole('heading', { name: 'Fuel receipt saved', level: 1 })).toBeInTheDocument();
    expect(screen.getByText(sentence('06 FS 102: 48.5 L for 2,134.00 TRY.'))).toBeInTheDocument();
    expect(screen.getByText('44.00 TRY / L')).toBeInTheDocument();
    expect(screen.getByText('59,880 km')).toBeInTheDocument();
    expect(body).toEqual({
      vehicleId: VEHICLE.id,
      liters: 48.5,
      totalPrice: 2134,
      odometerKm: 59880,
      fullTank: true,
      station: 'Shell Eskişehir Yolu',
      filledAt: '2026-12-01T14:20:00+03:00',
    });

    await user.click(screen.getByRole('button', { name: 'Record another receipt' }));
    expect(screen.getByLabelText('Vehicle')).toHaveValue('');
  });

  it('shows the server message when the litres exceed the tank (422 FUEL_EXCEEDS_TANK)', async () => {
    stub(() =>
      json(
        { type: 'https://fleetsync.local/problems/fuel-exceeds-tank', title: 'Litres exceed tank capacity', status: 422, code: 'FUEL_EXCEEDS_TANK', detail: 'The tank of 06 FS 102 holds 90 L; the receipt shows 120 L.' },
        422,
      ),
    );
    const user = renderPage();
    await fill(user, '120');
    await user.click(screen.getByRole('button', { name: 'Save receipt' }));

    const alert = await screen.findByRole('alert');
    expect(alert).toHaveTextContent('Litres exceed tank capacity');
    expect(alert).toHaveTextContent('The tank of 06 FS 102 holds 90 L; the receipt shows 120 L.');
    expect(screen.getByRole('heading', { name: 'Fuel receipts', level: 1 })).toBeInTheDocument();
  });

  it('shows 400 validation and 404 problems from the server', async () => {
    let answer = json({ title: 'Validation failed', status: 400, code: 'VALIDATION_ERROR', detail: '1 field is invalid.' }, 400);
    stub(() => answer);
    const user = renderPage();
    await fill(user);
    await user.click(screen.getByRole('button', { name: 'Save receipt' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('Validation failed');

    answer = json({ title: 'Not found', status: 404, code: 'NOT_FOUND', detail: 'Vehicle not found.' }, 404);
    await user.click(screen.getByRole('button', { name: 'Save receipt' }));
    expect(await screen.findByText('Vehicle not found.')).toBeInTheDocument();
  });

  it('shows a consumption anomaly attached to a saved receipt', async () => {
    stub(() =>
      json(
        {
          ...RECEIPT,
          anomaly: { receiptId: 'f1', vehicleId: VEHICLE.id, plate: '06 FS 102', type: 'CONSUMPTION_SPIKE', measuredLPer100Km: 14.6, baselineLPer100Km: 10.8, deviationPercent: 35.2, detectedAt: '2026-12-12T14:20:00+03:00' },
        },
        201,
      ),
    );
    const user = renderPage();
    await fill(user);
    await user.click(screen.getByRole('button', { name: 'Save receipt' }));
    expect(await screen.findByText('Consumption spike detected')).toBeInTheDocument();
    expect(screen.getByText(/14\.6 L\/100 km against an average of 10\.8 L\/100 km \(\+35\.2%\)/)).toBeInTheDocument();
  });

  it('checks the form before sending', async () => {
    const fetchMock = stub(() => json(RECEIPT, 201));
    const user = renderPage();
    await screen.findByRole('option', { name: /06 FS 102/ });
    await user.click(screen.getByRole('button', { name: 'Save receipt' }));

    expect(screen.getByText('Choose the vehicle.')).toBeInTheDocument();
    expect(screen.getByText('Enter the litres, more than 0.')).toBeInTheDocument();
    expect(screen.getByText('Enter the total amount, more than 0.')).toBeInTheDocument();
    expect(screen.getByText('Enter the odometer reading in km.')).toBeInTheDocument();
    expect(fetchMock.mock.calls.some(([r]) => r.method === 'POST')).toBe(false);
  });

  it('reports a server that cannot be reached', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => Promise.reject(new TypeError('fetch failed'))));
    renderPage();
    expect(await screen.findByRole('alert')).toHaveTextContent('Server not reachable');
    expect(screen.getByRole('button', { name: 'Save receipt' })).toBeDisabled();
  });
});

describe('fuel helpers', () => {
  const ok: FuelForm = { vehicleId: 'v', liters: '48,5', totalPrice: '2134', odometerKm: '59880', fullTank: true, station: '', filledAt: '2026-12-12T14:20' };

  it('validates the NewFuelReceipt limits', () => {
    expect(validateFuel(ok, '2026-12-12T15:00')).toEqual({});
    expect(validateFuel({ ...ok, liters: '0' }, '2026-12-12T15:00').liters).toBeDefined();
    expect(validateFuel({ ...ok, totalPrice: '-1' }, '2026-12-12T15:00').totalPrice).toBeDefined();
    expect(validateFuel({ ...ok, filledAt: '2026-12-13T09:00' }, '2026-12-12T15:00').filledAt).toBe('The fill-up cannot be in the future.');
    expect(validateFuel({ ...ok, filledAt: '' }, '2026-12-12T15:00').filledAt).toBeDefined();
    expect(validateFuel({ ...ok, station: 'x'.repeat(121) }, '2026-12-12T15:00').station).toBe('At most 120 characters.');
  });

  it('formats the current time and the anomaly text', () => {
    expect(nowLocal(new Date(2026, 11, 12, 9, 5))).toBe('2026-12-12T09:05');
    expect(
      anomalyText({ receiptId: 'f', vehicleId: 'v', plate: '06 FS 102', type: 'OUTSIDE_RESERVATION', detectedAt: '2026-12-12T09:05:00+03:00' }),
    ).toMatch(/not inside any reservation/);
    expect(anomalyText({ receiptId: 'f', vehicleId: 'v', plate: '06 FS 102', type: 'CONSUMPTION_SPIKE', detectedAt: '2026-12-12T09:05:00+03:00' })).toBe(
      "Consumption is more than 25% above the vehicle's average. The fleet manager can see it in the fuel history.",
    );
  });
});
