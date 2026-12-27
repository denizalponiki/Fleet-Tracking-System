import { Icon, type IconName } from '../components/Icon';
import { label } from '../components/labels';
import { formatLitres } from './fuel';
import { formatKm, maintenanceDetail, type Vehicle } from './vehicles';

function Tile({ icon, name, value }: { icon: IconName; name: string; value: string }) {
  return (
    <div className="flex flex-col items-center gap-0.5 rounded-xl bg-tint-100 px-1.5 py-2.5 text-center">
      {/* The value stands above its name, but the name is read first. */}
      <dt className="order-last text-xs text-slate-600">{name}</dt>
      <dd className="flex flex-col items-center gap-1 text-[15px] font-bold leading-tight text-navy [overflow-wrap:anywhere]">
        <Icon name={icon} className="text-primary" />
        {value}
      </dd>
    </div>
  );
}

/** Type, seats and fuel at a glance: three tiles with the odometer below. With `full`, every detail is a tile. */
export function VehicleSpecs({ vehicle, full = false }: { vehicle: Vehicle; full?: boolean }) {
  return (
    <dl className={`grid gap-2 ${full ? 'grid-cols-2 md:grid-cols-4' : 'grid-cols-3'}`}>
      <Tile icon="car" name="Type" value={label(vehicle.type)} />
      <Tile icon="users" name="Seats" value={String(vehicle.seatCount)} />
      <Tile icon="fuel" name="Fuel" value={label(vehicle.fuelType)} />
      {full ? (
        <>
          <Tile icon="gauge" name="Odometer" value={formatKm(vehicle.odometerKm)} />
          <Tile icon="tag" name="Brand and model" value={vehicle.brandModel || '—'} />
          <Tile icon="calendar" name="Model year" value={vehicle.modelYear == null ? '—' : String(vehicle.modelYear)} />
          <Tile icon="drop" name="Tank capacity" value={formatLitres(vehicle.tankCapacityLiters)} />
          <Tile icon="id-card" name="Required licence" value={`Class ${vehicle.requiredLicenseClass}`} />
        </>
      ) : (
        <div className="col-span-3 flex items-center justify-between gap-3 px-1 pt-1.5">
          <dt className="flex items-center gap-2 text-sm text-slate-600">
            <Icon name="gauge" className="text-primary" />
            Odometer
          </dt>
          <dd className="text-lg font-bold text-navy">{formatKm(vehicle.odometerKm)}</dd>
        </div>
      )}
    </dl>
  );
}

const MAINTENANCE_BOX = {
  OK: 'bg-green-50 text-green-800',
  DUE_SOON: 'bg-amber-50 text-amber-800',
  DUE: 'bg-red-50 text-red-800',
} as const;

/** The most critical maintenance rule, on the vehicle card and on the details page. */
export function MaintenanceBox({ vehicle }: { vehicle: Vehicle }) {
  const m = vehicle.maintenance;
  return (
    <div className={`rounded-lg px-3 py-2.5 text-[13px] ${MAINTENANCE_BOX[m.overallStatus]}`}>
      <p className="font-semibold">Maintenance: {label(m.overallStatus)}</p>
      <p>{maintenanceDetail(m)}</p>
    </div>
  );
}

/** The facts of `VehicleSummary` on one line, for the lists of a trip search. */
export function VehicleSpecLine({ vehicle, showStatus = false }: { vehicle: Pick<Vehicle, 'type' | 'seatCount' | 'odometerKm' | 'status'>; showStatus?: boolean }) {
  const items: [IconName, string][] = [
    ['car', label(vehicle.type)],
    ['users', `${vehicle.seatCount} seats`],
    ['gauge', formatKm(vehicle.odometerKm)],
  ];
  return (
    <ul className="mt-3 flex flex-wrap gap-x-4 gap-y-1.5 text-sm font-medium text-navy">
      {items.map(([icon, text]) => (
        <li key={icon} className="flex items-center gap-1.5">
          <Icon name={icon} size={18} className="text-primary" />
          {text}
        </li>
      ))}
      {showStatus && <li className="font-normal text-slate-600">Now: {label(vehicle.status).toLowerCase()}</li>}
    </ul>
  );
}
