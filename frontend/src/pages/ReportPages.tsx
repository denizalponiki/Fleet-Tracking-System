import { useCallback, useState, type ReactNode } from 'react';
import { NavLink } from 'react-router-dom';
import { api } from '../api/client';
import { problemMessage } from '../api/problem';
import { Banner } from '../components/Banner';
import { Button } from '../components/Button';
import { label } from '../components/labels';
import { PageHeader } from '../components/PageHeader';
import { Loaded, PercentBar, PeriodPicker, ReportTable, StatTile } from './ReportParts';
import { getCarbonReport, getCostReport, getUtilizationReport } from './reportApi';
import { csvFileName, decimal, decimalOrDash, hours, integer, percent, perKm, REPORT_TABS, saveFile, sum, type Period } from './reports';
import { useLoad } from './useLoad';
import { usePeriod } from './usePeriod';

type ReportPath = '/reports/cost' | '/reports/carbon' | '/reports/utilization';

/** US-37 / ADR-006: the server writes the CSV (`Accept: text/csv`); the browser only saves it. */
function ExportCsv({ path, period }: { path: ReportPath; period: Period }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<{ title: string; detail: string } | null>(null);

  async function download() {
    setBusy(true);
    setError(null);
    try {
      const { data, error: problem, response } = await api.GET(path, {
        params: { query: period },
        headers: { Accept: 'text/csv' },
        parseAs: 'blob',
      });
      const isCsv = response.headers.get('Content-Type')?.includes('text/csv');
      if (data && isCsv) saveFile(data as Blob, csvFileName(response.headers.get('Content-Disposition'), path.replace('/reports/', ''), period));
      else setError(problemMessage(problem, 'The CSV file could not be downloaded.'));
    } catch {
      setError({ title: 'Server not reachable', detail: 'Check your connection and try again.' });
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="flex flex-col items-end gap-2">
      <Button onClick={download} loading={busy}>
        Export CSV
      </Button>
      {error && (
        <Banner tone="danger" title={error.title}>
          {error.detail}
        </Banner>
      )}
    </div>
  );
}

function ReportLayout({ title, subtitle, path, children }: { title: string; subtitle: string; path: ReportPath; children: (period: Period) => ReactNode }) {
  const { period, setPeriod, search } = usePeriod();
  const key = `${period.from}_${period.to}`;
  return (
    <>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <PageHeader title={title} subtitle={subtitle} />
        <ExportCsv key={key} path={path} period={period} />
      </div>
      <nav aria-label="Reports" className="flex w-fit max-w-full flex-wrap gap-1 rounded-xl bg-tint-100 p-1">
        {REPORT_TABS.map((tab) => (
          <NavLink
            key={tab.to}
            to={{ pathname: tab.to, search }}
            className={({ isActive }) => `rounded-lg px-4 py-2 text-sm ${isActive ? 'bg-white font-semibold text-navy shadow-sm' : 'text-slate-700 hover:bg-white/60'}`}
          >
            {tab.label}
          </NavLink>
        ))}
      </nav>
      <PeriodPicker key={key} period={period} onChange={setPeriod} />
      {children(period)}
    </>
  );
}

const TILES = 'grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3';

function CostContent({ period }: { period: Period }) {
  const request = useCallback(() => getCostReport(period), [period]);
  const load = useLoad(request, 'The cost report could not be loaded.');
  return (
    <Loaded load={load} what="the cost report">
      {(report) => {
        const distance = sum(report.items, (i) => i.km);
        const withTrips = report.items.filter((i) => i.km > 0).length;
        const average = perKm(report.totalCost, distance);
        return (
          <>
            <dl className={TILES}>
              <StatTile icon="chart" label="Total cost" value={`${decimal(report.totalCost)} ${report.currency}`} note="Fuel, expenses and maintenance" />
              <StatTile icon="car" label="Distance" value={`${integer(distance)} km`} note={withTrips === 1 ? '1 vehicle with trips' : `${withTrips} vehicles with trips`} />
              <StatTile icon="gauge" label="Cost per km" value={average === null ? '—' : `${decimal(average)} ${report.currency}`} note={average === null ? 'No distance in this period' : 'Total cost ÷ distance'} />
            </dl>
            <ReportTable
              caption="Cost per vehicle"
              items={report.items}
              totalLabel={`Total (${report.currency})`}
              columns={[
                { header: 'Km', cell: (i) => integer(i.km), total: integer(distance) },
                { header: 'Fuel', cell: (i) => decimal(i.fuelCost), total: decimal(sum(report.items, (i) => i.fuelCost)) },
                { header: 'Expenses', cell: (i) => decimal(i.expenseCost), total: decimal(sum(report.items, (i) => i.expenseCost)) },
                { header: 'Maintenance', cell: (i) => decimal(i.maintenanceCost), total: decimal(sum(report.items, (i) => i.maintenanceCost)) },
                { header: 'Total', cell: (i) => decimal(i.totalCost), total: decimal(report.totalCost), strong: true },
                { header: 'Cost / km', cell: (i) => decimalOrDash(i.costPerKm), total: decimalOrDash(average) },
              ]}
            />
          </>
        );
      }}
    </Loaded>
  );
}

function CarbonContent({ period }: { period: Period }) {
  const request = useCallback(() => getCarbonReport(period), [period]);
  const load = useLoad(request, 'The carbon report could not be loaded.');
  return (
    <Loaded load={load} what="the carbon report">
      {(report) => {
        const distance = sum(report.items, (i) => i.km);
        const liters = sum(report.items, (i) => i.liters);
        const kgPerKm = perKm(report.totalKgCo2, distance);
        const gramsPerKm = kgPerKm === null ? null : kgPerKm * 1000;
        const saved = report.rideSharingSavedKgCo2;
        const factors = Object.entries(report.emissionFactors);
        return (
          <>
            <dl className={TILES}>
              <StatTile icon="fuel" label="Total emissions" value={`${decimal(report.totalKgCo2)} kg CO₂`} note={`${decimal(liters)} L of fuel`} />
              <StatTile icon="gauge" label="Emissions per km" value={gramsPerKm === null ? '—' : `${decimal(gramsPerKm)} g`} note={gramsPerKm === null ? 'No distance in this period' : `CO₂ over ${integer(distance)} km`} />
              <StatTile icon="users" label="Saved by ride sharing" value={saved == null ? '—' : `${decimal(saved)} kg CO₂`} note="Estimate: trips that needed no second vehicle" />
            </dl>
            <ReportTable
              caption="Carbon footprint per vehicle"
              items={report.items}
              totalLabel="Total"
              columns={[
                { header: 'Fuel type', cell: (i) => label(i.fuelType), text: true },
                { header: 'Litres', cell: (i) => decimal(i.liters), total: decimal(liters) },
                { header: 'Km', cell: (i) => integer(i.km), total: integer(distance) },
                { header: 'kg CO₂', cell: (i) => decimal(i.kgCo2), total: decimal(report.totalKgCo2), strong: true },
                { header: 'g CO₂ / km', cell: (i) => decimalOrDash(i.gCo2PerKm), total: decimalOrDash(gramsPerKm) },
              ]}
            />
            {factors.length > 0 && (
              <Banner title="How it is calculated">
                kg CO₂ = litres × emission factor. Factors per litre: {factors.map(([fuel, factor]) => `${label(fuel)} ${decimal(factor)}`).join(' · ')}.
              </Banner>
            )}
          </>
        );
      }}
    </Loaded>
  );
}

function UtilizationContent({ period }: { period: Period }) {
  const request = useCallback(() => getUtilizationReport(period), [period]);
  const load = useLoad(request, 'The utilisation report could not be loaded.');
  return (
    <Loaded load={load} what="the utilisation report">
      {(report) => {
        const reserved = sum(report.items, (i) => i.reservedHours);
        const available = sum(report.items, (i) => i.availableHours);
        return (
          <>
            <dl className={TILES}>
              <StatTile icon="gauge" label="Fleet utilisation" value={percent(report.fleetUtilizationPercent)} note="Reserved ÷ available working hours" />
              <StatTile icon="clipboard-list" label="Reserved" value={`${hours(reserved)} h`} note="Inside working hours" />
              <StatTile icon="calendar" label="Available" value={`${hours(available)} h`} note="Without maintenance and out-of-service time" />
            </dl>
            <ReportTable
              caption="Utilisation per vehicle"
              items={report.items}
              totalLabel="Fleet"
              columns={[
                { header: 'Reserved (h)', cell: (i) => hours(i.reservedHours), total: hours(reserved) },
                { header: 'Available (h)', cell: (i) => hours(i.availableHours), total: hours(available) },
                { header: 'Utilisation', cell: (i) => percent(i.utilizationPercent), total: percent(report.fleetUtilizationPercent), strong: true },
                { header: 'Share of available time', cell: (i) => <PercentBar value={i.utilizationPercent} />, total: <PercentBar value={report.fleetUtilizationPercent} />, text: true },
              ]}
            />
            <Banner title="How it is calculated">
              Working days are Monday to Friday, {report.workingHoursPerDay} hours a day (Europe/Istanbul). Reservations outside working hours are not counted.
            </Banner>
          </>
        );
      }}
    </Loaded>
  );
}

/** US-45 · Screen F3 (Figma): cost per vehicle. */
export function CostReportPage() {
  return (
    <ReportLayout title="Cost report" subtitle="Fuel, expense and maintenance cost per vehicle for the selected period." path="/reports/cost">
      {(period) => <CostContent period={period} />}
    </ReportLayout>
  );
}

/** US-45: carbon footprint per vehicle and the saving of shared rides. */
export function CarbonReportPage() {
  return (
    <ReportLayout title="Carbon footprint" subtitle="CO₂ emissions per vehicle and the saving of shared rides for the selected period." path="/reports/carbon">
      {(period) => <CarbonContent period={period} />}
    </ReportLayout>
  );
}

/** US-45: reserved against available working hours per vehicle. */
export function UtilizationReportPage() {
  return (
    <ReportLayout title="Utilisation" subtitle="How much of the available working time each vehicle was reserved." path="/reports/utilization">
      {(period) => <UtilizationContent period={period} />}
    </ReportLayout>
  );
}
