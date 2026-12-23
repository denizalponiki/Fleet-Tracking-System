import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api/client';
import { problemMessage } from '../api/problem';
import { LoadError } from '../components/LoadError';
import { Chip } from '../components/Chip';
import { label } from '../components/labels';
import { PageHeader } from '../components/PageHeader';
import { statusTone } from '../components/status';
import {
  formatKm,
  maintenanceDetail,
  needsAttention,
  PAGE_SIZE,
  STATUS_TABS,
  vehicleSummary,
  type Vehicle,
  type VehicleStatus,
} from './vehicles';

type Load =
  | { state: 'loading' }
  | { state: 'error'; title: string; detail: string }
  | { state: 'done'; vehicles: Vehicle[]; total: number };

const MAINTENANCE_BOX = {
  OK: 'bg-green-50 text-green-800',
  DUE_SOON: 'bg-amber-50 text-amber-800',
  DUE: 'bg-red-50 text-red-800',
} as const;

const CARD_BORDER = {
  OK: 'border-transparent',
  DUE_SOON: 'border-amber-400',
  DUE: 'border-red-500',
} as const;

function VehicleCard({ vehicle }: { vehicle: Vehicle }) {
  const m = vehicle.maintenance;
  return (
    <li
      data-testid="vehicle-card"
      data-attention={needsAttention(vehicle) || undefined}
      className={`relative flex flex-col gap-2 rounded-2xl border-2 bg-white p-5 shadow-card ${CARD_BORDER[m.overallStatus]}`}
    >
      <div className="flex items-start justify-between gap-3">
        <h2 className="text-xl font-bold text-slate-900">
          {/* The link covers the whole card. */}
          <Link to={`/vehicles/${vehicle.id}`} className="after:absolute after:inset-0 after:rounded-2xl hover:text-primary hover:underline">
            {vehicle.plate}
          </Link>
        </h2>
        <Chip tone={statusTone(vehicle.status)}>{label(vehicle.status)}</Chip>
      </div>
      <p className="text-sm text-slate-600">{vehicleSummary(vehicle)}</p>
      <p className="text-[15px] text-slate-800">Odometer: {formatKm(vehicle.odometerKm)}</p>
      <div className={`mt-1 rounded-lg px-3 py-2.5 text-[13px] ${MAINTENANCE_BOX[m.overallStatus]}`}>
        <p className="font-semibold">Maintenance: {label(m.overallStatus)}</p>
        <p>{maintenanceDetail(m)}</p>
      </div>
    </li>
  );
}

/** US-39 · Screen F2 (Figma): every vehicle as a card with status, odometer and next service. */
export function VehiclesPage() {
  const [load, setLoad] = useState<Load>({ state: 'loading' });
  const [filter, setFilter] = useState<VehicleStatus | null>(null);

  useEffect(() => {
    let active = true;
    api
      .GET('/vehicles', { params: { query: { size: PAGE_SIZE } } })
      .then(({ data, error }) => {
        if (!active) return;
        if (data) setLoad({ state: 'done', vehicles: data.content, total: data.page.totalElements });
        else setLoad({ state: 'error', ...problemMessage(error, 'The vehicle list could not be loaded.') });
      })
      .catch(() => {
        if (active) setLoad({ state: 'error', title: 'Server not reachable', detail: 'Check your connection and try again.' });
      });
    return () => {
      active = false;
    };
  }, []);

  const vehicles = load.state === 'done' ? load.vehicles : [];
  const shown = filter ? vehicles.filter((v) => v.status === filter) : vehicles;

  return (
    <>
      <PageHeader title="Vehicles" subtitle="Every vehicle with its current status and the most critical maintenance rule. Choose a vehicle for its details." />

      {load.state === 'loading' && (
        <p role="status" className="text-sm text-slate-600">
          Loading vehicles…
        </p>
      )}

      {load.state === 'error' && (
        <div>
          <LoadError title={load.title} detail={load.detail} />
        </div>
      )}

      {load.state === 'done' && (
        <>
          <div role="group" aria-label="Filter by status" className="flex w-fit max-w-full flex-wrap gap-1 rounded-xl bg-tint-100 p-1">
            {STATUS_TABS.map((tab) => {
              const count = tab.status ? vehicles.filter((v) => v.status === tab.status).length : vehicles.length;
              const selected = filter === tab.status;
              return (
                <button
                  key={tab.label}
                  type="button"
                  aria-pressed={selected}
                  onClick={() => setFilter(tab.status)}
                  className={`rounded-lg px-4 py-2 text-sm ${selected ? 'bg-white font-semibold text-navy shadow-sm' : 'text-slate-700 hover:bg-white/60'}`}
                >
                  {tab.label} ({count})
                </button>
              );
            })}
          </div>

          {load.total > vehicles.length && (
            <p className="text-sm text-slate-600">
              Showing the first {vehicles.length} of {load.total} vehicles.
            </p>
          )}

          {shown.length === 0 ? (
            <p className="text-sm text-slate-600">No vehicles with this status.</p>
          ) : (
            <ul className="grid grid-cols-1 gap-6 md:grid-cols-2 xl:grid-cols-3">
              {shown.map((v) => (
                <VehicleCard key={v.id} vehicle={v} />
              ))}
            </ul>
          )}
        </>
      )}
    </>
  );
}
