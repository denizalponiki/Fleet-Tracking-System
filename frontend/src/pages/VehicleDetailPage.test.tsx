import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { ROUTER_FUTURE } from '../App';
import { sentence } from '../test/sentence';
import { DamageReportPage } from './DamageReportPage';
import type { DamageReport } from './handover';
import type { MaintenanceRecord } from './maintenance';
import { VehicleDetailPage } from './VehicleDetailPage';
import { validateVehicle, vehicleChanges, vehicleForm, type Vehicle } from './vehicles';

const VEHICLE: Vehicle = {
  id: 'v102', plate: '06 FS 102', brandModel: 'Ford Transit', type: 'MINIBUS', seatCount: 9, fuelType: 'DIESEL', tankCapacityLiters: 90, requiredLicenseClass: 'D1',
  odometerKm: 59450, status: 'AVAILABLE', maintenance: { overallStatus: 'OK' },
};
const UMUT = { id: 'u2', fullName: 'Umut Kaya' };
const DAMAGES: DamageReport[] = [
  { id: 'd2', vehicleId: 'v102', area: 'FRONT', severity: 'SEVERE', description: 'Radiator is leaking', reportedBy: UMUT, reportedAt: '2026-11-09T18:00:00+03:00' },
  { id: 'd1', vehicleId: 'v102', area: 'LEFT', severity: 'MINOR', description: 'Scratch on the door', reportedBy: UMUT, reportedAt: '2026-11-01T09:00:00+03:00' },
];
const SERVICE: MaintenanceRecord = {
  id: 's1', vehicleId: 'v102', ruleCodes: ['OIL_CHANGE', 'INSPECTION'], odometerKm: 50000, performedAt: '2026-08-14', cost: 4500, workshop: 'Campus garage', notes: null,
  recordedBy: { id: 'u3', fullName: 'Ali Usta' }, resolvedAlertIds: [], vehicleStatus: 'AVAILABLE',
};

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': status >= 400 ? 'application/problem+json' : 'application/json' } });
}

type Handler = (body: unknown) => Response;

function open(path: string, routes: Record<string, Handler> = {}) {
  const all: Record<string, Handler> = {
    'GET /vehicles': () => json({ content: [VEHICLE], page: { page: 0, size: 100, totalElements: 1, totalPages: 1 } }),
    'GET /vehicles/v102': () => json(VEHICLE),
    'GET /vehicles/v102/damage-reports': () => json([]),
    'GET /vehicles/v102/maintenance-records': () => json([]),
    ...routes,
  };
  const calls: { key: string; body: unknown }[] = [];
  vi.stubGlobal('fetch', async (request: Request) => {
    const key = `${request.method} ${new URL(request.url).pathname.replace('/api/v1', '')}`;
    const body = request.method === 'GET' ? undefined : await request.json();
    calls.push({ key, body });
    return all[key] ? all[key](body) : json({ title: 'Not found', status: 404, detail: `No ${key}` }, 404);
  });
  render(
    <MemoryRouter initialEntries={[path]} future={ROUTER_FUTURE}>
      <Routes>
        <Route path="/vehicles/:vehicleId" element={<VehicleDetailPage />} />
        <Route path="/damage-reports" element={<DamageReportPage />} />
      </Routes>
    </MemoryRouter>,
  );
  return { user: userEvent.setup(), calls, sent: () => calls.filter((c) => !c.key.startsWith('GET')) };
}

afterEach(() => vi.unstubAllGlobals());

describe('VehicleDetailPage', () => {
  it('US-09 AC1: takes an available vehicle out of service with a reason', async () => {
    const { user, sent } = open('/vehicles/v102', { 'POST /vehicles/v102/status': () => json({ ...VEHICLE, status: 'OUT_OF_SERVICE' }) });
    await user.click(await screen.findByRole('button', { name: 'Change status' }));
    await user.click(screen.getByRole('button', { name: 'Save status' }));
    expect(screen.getByText('Choose the new status.')).toBeInTheDocument();
    expect(screen.getByText('Write the reason in 3–300 characters.')).toBeInTheDocument();
    expect(sent()).toEqual([]);

    await user.selectOptions(screen.getByLabelText('New status'), 'OUT_OF_SERVICE');
    await user.type(screen.getByLabelText('Reason'), ' Cracked windscreen ');
    await user.click(screen.getByRole('button', { name: 'Save status' }));
    expect(await screen.findByText('The vehicle is now out of service.')).toBeInTheDocument();
    expect(sent()).toEqual([{ key: 'POST /vehicles/v102/status', body: { status: 'OUT_OF_SERVICE', reason: 'Cracked windscreen' } }]);
    expect(screen.getByText('Out of service')).toBeInTheDocument();
  });

  it('US-09 AC2: a vehicle in maintenance cannot be released by hand', async () => {
    open('/vehicles/v102', { 'GET /vehicles/v102': () => json({ ...VEHICLE, status: 'IN_MAINTENANCE' }) });
    expect(await screen.findByText('It becomes available again when the maintenance officer records the service.')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Change status' })).not.toBeInTheDocument();
  });

  it('US-09: sends only the details that changed', async () => {
    const { user, sent } = open('/vehicles/v102', { 'PATCH /vehicles/v102': () => json({ ...VEHICLE, seatCount: 8 }) });
    await user.click(await screen.findByRole('button', { name: 'Edit details' }));
    await user.clear(screen.getByLabelText('Seats'));
    await user.type(screen.getByLabelText('Seats'), '8');
    await user.click(screen.getByRole('button', { name: 'Save details' }));
    expect(await screen.findByText('The vehicle details were saved.')).toBeInTheDocument();
    expect(sent()).toEqual([{ key: 'PATCH /vehicles/v102', body: { seatCount: 8 } }]);
    expect(screen.getByText('Seats').parentElement).toHaveTextContent('Seats8');
  });

  it('shows why the server refused a change and keeps the form open', async () => {
    const problem = { title: 'Invalid status transition', status: 409, code: 'INVALID_STATUS_TRANSITION', detail: 'A vehicle that is IN_USE cannot be set to OUT_OF_SERVICE manually.' };
    const { user } = open('/vehicles/v102', { 'POST /vehicles/v102/status': () => json(problem, 409) });
    await user.click(await screen.findByRole('button', { name: 'Change status' }));
    await user.selectOptions(screen.getByLabelText('New status'), 'OUT_OF_SERVICE');
    await user.type(screen.getByLabelText('Reason'), 'Flat tyre');
    await user.click(screen.getByRole('button', { name: 'Save status' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('A vehicle that is in use cannot be set to out of service manually.');
    expect(screen.getByLabelText('Reason')).toHaveValue('Flat tyre');
  });

  it('US-17 and US-28 AC2: lists the services and the damage in the order of the server', async () => {
    open('/vehicles/v102', { 'GET /vehicles/v102/damage-reports': () => json(DAMAGES), 'GET /vehicles/v102/maintenance-records': () => json([SERVICE]) });
    const damages = await screen.findAllByTestId('damage');
    expect(damages.map((d) => within(d).getByText(/leaking|Scratch/).textContent)).toEqual(['Radiator is leaking', 'Scratch on the door']);
    expect(within(damages[0]!).getByText('Severe')).toBeInTheDocument();
    const service = await screen.findByTestId('service');
    expect(within(service).getByText('Oil change, Inspection')).toBeInTheDocument();
    expect(within(service).getByText('4,500.00 TRY')).toBeInTheDocument();
    expect(within(service).getByText('14 Aug 2026 · 50,000 km · Campus garage · Ali Usta')).toBeInTheDocument();
  });

  it('says when there is no service and no damage, and when the vehicle does not exist', async () => {
    open('/vehicles/v102');
    expect(await screen.findByText('No service recorded.')).toBeInTheDocument();
    expect(await screen.findByText('No damage reported.')).toBeInTheDocument();
  });

  it('shows the error of an unknown vehicle', async () => {
    open('/vehicles/nope');
    expect(await screen.findByRole('alert')).toHaveTextContent('No GET /vehicles/nope');
  });
});

describe('DamageReportPage (US-28)', () => {
  it('AC1: reports damage outside a handover and loads the history again', async () => {
    const { user, calls, sent } = open('/damage-reports', { 'POST /damage-reports': () => json(DAMAGES[1], 201) });
    await screen.findByRole('option', { name: '06 FS 102 · Minibus' });
    await user.click(screen.getByRole('button', { name: 'Send report' }));
    expect(screen.getByText('Choose the vehicle.')).toBeInTheDocument();
    expect(screen.getByText('Choose an area.')).toBeInTheDocument();
    expect(sent()).toEqual([]);

    await user.selectOptions(screen.getByLabelText('Vehicle'), 'v102');
    await user.selectOptions(screen.getByLabelText('Area'), 'LEFT');
    await user.selectOptions(screen.getByLabelText('Severity'), 'MINOR');
    await user.type(screen.getByLabelText('Description'), 'Scratch on the door');
    await user.click(screen.getByRole('button', { name: 'Send report' }));
    expect(await screen.findByText(sentence('06 FS 102: left, minor damage.'))).toBeInTheDocument();
    expect(sent()).toEqual([{ key: 'POST /damage-reports', body: { vehicleId: 'v102', area: 'LEFT', severity: 'MINOR', description: 'Scratch on the door' } }]);
    expect(calls.filter((c) => c.key === 'GET /vehicles/v102/damage-reports')).toHaveLength(2);
    expect(screen.getByLabelText('Description')).toHaveValue('');
  });
});

describe('vehicle details form', () => {
  it('checks the limits of the contract', () => {
    const form = vehicleForm(VEHICLE);
    expect(validateVehicle(form, VEHICLE)).toEqual({});
    expect(Object.keys(validateVehicle({ ...form, modelYear: '1889', seatCount: '0', tankCapacityLiters: '301' }, VEHICLE))).toEqual(['modelYear', 'seatCount', 'tankCapacityLiters']);
    expect(validateVehicle({ ...form, modelYear: '' }, { ...VEHICLE, modelYear: 2022 }).modelYear).toBeDefined();
    expect(vehicleChanges(form, VEHICLE)).toEqual({});
  });
});
