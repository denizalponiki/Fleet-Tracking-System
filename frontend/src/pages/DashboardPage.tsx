import { useCallback } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api/client';
import { Chip } from '../components/Chip';
import { label } from '../components/labels';
import { PageHeader } from '../components/PageHeader';
import { statusTone } from '../components/status';
import { useOpenAlerts } from '../maintenance/openAlerts';
import { Loaded, PercentBar, PeriodPicker, StatTile } from './ReportParts';
import { getUtilizationReport } from './reportApi';
import { decimal, hours, integer, percent, type FleetSummary, type Period } from './reports';
import { useLoad } from './useLoad';
import { usePeriod } from './usePeriod';

const STATUSES = [
  { status: 'AVAILABLE', bar: 'bg-green-600' },
  { status: 'IN_USE', bar: 'bg-primary' },
  { status: 'IN_MAINTENANCE', bar: 'bg-amber-500' },
  { status: 'OUT_OF_SERVICE', bar: 'bg-slate-500' },
] as const;

const CARD = 'rounded-2xl bg-white p-6 shadow-card';
const CARD_TITLE = 'text-lg font-semibold text-navy';
const ALERTS_SHOWN = 3;

function SummaryTiles({ summary }: { summary: FleetSummary }) {
  return (
    <dl className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
      <StatTile icon="car" label="Vehicles" value={integer(summary.totalVehicles)} note={summary.activeReservations === 1 ? '1 active reservation' : `${integer(summary.activeReservations)} active reservations`} />
      <StatTile icon="chart" label="Total cost" value={`${decimal(summary.totalCost)} TRY`} note="Fuel, expenses and maintenance" />
      <StatTile icon="fuel" label="Carbon footprint" value={`${decimal(summary.totalKgCo2)} kg`} note="CO₂ from fuel" />
      <StatTile icon="gauge" label="Utilisation" value={percent(summary.fleetUtilizationPercent)} note="Reserved ÷ available working hours" />
      <StatTile icon="bell" label="Open alerts" value={integer(summary.openMaintenanceAlerts)} note="Maintenance, right now" />
      <StatTile icon="users" label="Shared rides" value={integer(summary.sharedRides)} note={`${integer(summary.savedKm)} km saved by ride sharing`} />
    </dl>
  );
}

function VehiclesByStatus({ summary }: { summary: FleetSummary }) {
  return (
    <section aria-labelledby="status-title" className={CARD}>
      <h2 id="status-title" className={CARD_TITLE}>
        Vehicles by status
      </h2>
      <div aria-hidden="true" className="mt-4 flex h-3 gap-0.5 overflow-hidden rounded-full bg-tint-100">
        {STATUSES.filter(({ status }) => summary.vehiclesByStatus[status] > 0).map(({ status, bar }) => (
          <span key={status} className={bar} style={{ flexGrow: summary.vehiclesByStatus[status] }} />
        ))}
      </div>
      <ul className="mt-4 flex flex-col gap-3">
        {STATUSES.map(({ status }) => (
          <li key={status} className="flex items-center justify-between">
            <Chip tone={statusTone(status)}>{label(status)}</Chip>
            <span className="font-bold tabular-nums text-navy">{summary.vehiclesByStatus[status]}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}

function UtilizationByVehicle({ period, search }: { period: Period; search: string }) {
  const request = useCallback(() => getUtilizationReport(period), [period]);
  const load = useLoad(request, 'The utilisation could not be loaded.');
  return (
    <section aria-labelledby="utilisation-title" className={CARD}>
      <h2 id="utilisation-title" className={CARD_TITLE}>
        Utilisation by vehicle
      </h2>
      <div className="mt-4">
        <Loaded load={load} what="utilisation">
          {(report) => {
            const top = [...report.items].sort((a, b) => b.utilizationPercent - a.utilizationPercent).slice(0, 5);
            return (
              <>
                {top.length === 0 && <p className="text-sm text-slate-600">There are no vehicles to report.</p>}
                <ul className="flex flex-col gap-4">
                  {top.map((item) => (
                    <li key={item.vehicleId}>
                      <p className="mb-1.5 flex items-baseline justify-between gap-3">
                        <span className="text-[15px] font-semibold text-navy">{item.plate}</span>
                        <span className="text-xs text-slate-600">
                          {percent(item.utilizationPercent)} · {hours(item.reservedHours)} of {hours(item.availableHours)} h
                        </span>
                      </p>
                      <PercentBar value={item.utilizationPercent} />
                    </li>
                  ))}
                </ul>
                {report.items.length > top.length && (
                  <Link to={{ pathname: '/reports/utilization', search }} className="mt-4 inline-block text-sm font-semibold text-primary hover:underline">
                    All {report.items.length} vehicles
                  </Link>
                )}
              </>
            );
          }}
        </Loaded>
      </div>
    </section>
  );
}

function NeedsAttention({ search }: { search: string }) {
  const request = useCallback(() => api.GET('/maintenance/alerts', { params: { query: { status: 'OPEN', size: ALERTS_SHOWN } } }), []);
  const load = useLoad(request, 'The alerts could not be loaded.', useOpenAlerts().version);
  return (
    <section aria-labelledby="attention-title" className={CARD}>
      <h2 id="attention-title" className={CARD_TITLE}>
        Needs attention
      </h2>
      <div className="mt-4">
        <Loaded load={load} what="alerts">
          {({ content, page }) =>
            content.length === 0 ? (
              <p className="text-sm text-slate-600">No open maintenance alerts.</p>
            ) : (
              <>
                <ul className="flex flex-col gap-3">
                  {content.map((alert) => (
                    <li key={alert.id} className={`rounded-xl p-4 ${alert.level === 'DUE' ? 'bg-red-50' : 'bg-amber-50'}`}>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-semibold text-navy">{alert.plate}</span>
                        <Chip tone={statusTone(alert.level)}>{label(alert.level)}</Chip>
                      </div>
                      <p className="mt-1 text-[13px] text-slate-800">{alert.message}</p>
                    </li>
                  ))}
                </ul>
                {page.totalElements > content.length && <p className="mt-3 text-xs text-slate-600">and {page.totalElements - content.length} more</p>}
              </>
            )
          }
        </Loaded>
      </div>
      <Link to={{ pathname: '/reports/cost', search }} className="mt-5 inline-flex rounded-[10px] border border-tint-300 px-[18px] py-3 text-sm font-semibold text-navy hover:bg-tint-100">
        Open reports
      </Link>
    </section>
  );
}

/** US-45 · Screen F1 (Figma): summary, cost, carbon and utilisation of the selected period on one page. */
export function DashboardPage() {
  const { period, setPeriod, search } = usePeriod();
  const request = useCallback(() => api.GET('/reports/summary', { params: { query: period } }), [period]);
  // The open alerts and the vehicle status follow the alert count in the top bar.
  const load = useLoad(request, 'The fleet summary could not be loaded.', useOpenAlerts().version);

  return (
    <>
      <PageHeader title="Fleet overview" subtitle="Status, cost, carbon and utilisation of the fleet for the selected period." />
      <PeriodPicker key={`${period.from}_${period.to}`} period={period} onChange={setPeriod} />
      <Loaded load={load} what="the fleet summary">
        {(summary) => <SummaryTiles summary={summary} />}
      </Loaded>
      <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-2 xl:grid-cols-3">
        {load.state === 'done' && <VehiclesByStatus summary={load.data} />}
        <UtilizationByVehicle period={period} search={search} />
        <NeedsAttention search={search} />
      </div>
    </>
  );
}
