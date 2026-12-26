import { useCallback } from 'react';
import { api } from '../api/client';
import { Chip } from '../components/Chip';
import { label } from '../components/labels';
import { Plate } from '../components/Plate';
import { anomalyDetail, formatLitres, formatTry, type FuelAnomaly } from './fuel';
import { formatDateTime, km } from './maintenance';
import { Loaded } from './ReportParts';
import { decimal, periodText, type Period } from './reports';
import { useLoad } from './useLoad';

const CARD = 'overflow-hidden rounded-2xl bg-white shadow-card';

/** AC2: a flagged receipt is marked with its type and the reason, never by colour alone. */
function Check({ anomaly }: { anomaly: FuelAnomaly | null | undefined }) {
  if (!anomaly) return <Chip tone="success">No anomaly</Chip>;
  return (
    <>
      <Chip tone="warning">{label(anomaly.type)}</Chip>
      <span className="mt-1.5 block text-xs text-amber-900">{anomalyDetail(anomaly)}</span>
    </>
  );
}

/** Average between full tanks (US-30). It is extra information, so the list stays usable when it cannot be loaded. */
function Consumption({ vehicleId, period }: { vehicleId: string; period?: Period }) {
  const request = useCallback(
    () => api.GET('/vehicles/{vehicleId}/consumption', { params: { path: { vehicleId }, query: period ?? {} } }),
    [vehicleId, period],
  );
  const load = useLoad(request, '');
  if (load.state !== 'done') return null;
  const { averageLPer100Km: average, baselineLPer100Km: baseline } = load.data;
  return (
    <p className="mt-1 text-sm text-slate-600">
      {average == null ? (
        'No average consumption yet: it needs two full-tank receipts.'
      ) : (
        <>
          Average consumption: <strong className="font-semibold text-navy">{decimal(average)} L/100 km</strong>
          {baseline != null && ` · all-time ${decimal(baseline)} L/100 km`}
        </>
      )}
    </p>
  );
}

/** US-44 · Screen S9 (Figma), right side: the receipts of one vehicle, newest first. Without `period` the server returns the last 92 days. */
export function FuelHistory({ vehicleId, plate, period, showRecorder = false }: { vehicleId: string; plate: string; period?: Period; showRecorder?: boolean }) {
  const request = useCallback(
    () => api.GET('/vehicles/{vehicleId}/fuel-receipts', { params: { path: { vehicleId }, query: period ?? {} } }),
    [vehicleId, period],
  );
  const load = useLoad(request, 'The fuel history could not be loaded.');
  const range = period ? periodText(period) : 'Last 92 days';

  return (
    <section aria-labelledby="history-title" className={CARD}>
      <div className="px-6 pb-4 pt-5">
        <h2 id="history-title" className="flex flex-wrap items-center gap-2.5 text-lg font-semibold text-navy">
          History <Plate>{plate}</Plate>
        </h2>
        <p className="text-xs text-slate-500">{range}</p>
        <Consumption vehicleId={vehicleId} period={period} />
      </div>
      <Loaded load={load} what="the fuel history" className="px-6 pb-5">
        {(receipts) =>
          receipts.length === 0 ? (
            <p className="px-6 pb-6 text-sm text-slate-600">No fuel receipts in this period.</p>
          ) : (
            <div role="region" aria-label={`Fuel receipts of ${plate}`} tabIndex={0} className="relative overflow-x-auto">
              <table className="w-full min-w-[620px] text-sm">
                <caption className="sr-only">Fuel receipts of {plate}, newest first</caption>
                <thead className="bg-[#EAF3FA] text-xs uppercase tracking-wide text-navy">
                  <tr>
                    <th scope="col" className="py-3 pl-6 pr-2 text-left font-bold">Filled at</th>
                    <th scope="col" className="px-2 py-3 text-right font-bold">Litres</th>
                    <th scope="col" className="px-2 py-3 text-right font-bold">Total</th>
                    <th scope="col" className="px-2 py-3 text-right font-bold">Odometer</th>
                    <th scope="col" className="py-3 pl-3 pr-6 text-left font-bold">Check</th>
                  </tr>
                </thead>
                <tbody>
                  {receipts.map((r) => (
                    <tr key={r.id} data-anomaly={r.anomaly?.type} className={`border-t border-line/60 align-top ${r.anomaly ? 'bg-amber-50' : ''}`}>
                      <td className="py-3.5 pl-6 pr-2 text-slate-900">
                        <span className="whitespace-nowrap font-medium">{formatDateTime(r.filledAt)}</span>
                        {(r.station || showRecorder) && (
                          <span className="block text-xs text-slate-600 [overflow-wrap:anywhere]">{[r.station, showRecorder ? r.recordedBy.fullName : null].filter(Boolean).join(' · ')}</span>
                        )}
                      </td>
                      <td className="whitespace-nowrap px-2 py-3.5 text-right tabular-nums text-slate-800">
                        {formatLitres(r.liters)}
                        <span className="block text-xs text-slate-600">{r.fullTank ? 'Full tank' : 'Partial'}</span>
                      </td>
                      <td className="whitespace-nowrap px-2 py-3.5 text-right tabular-nums text-slate-800">
                        {formatTry(r.totalPrice)}
                        <span className="block text-xs text-slate-600">{formatTry(r.unitPrice)} / L</span>
                      </td>
                      <td className="whitespace-nowrap px-2 py-3.5 text-right tabular-nums text-slate-800">{km(r.odometerKm)}</td>
                      <td className="py-3.5 pl-3 pr-6">
                        <Check anomaly={r.anomaly} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )
        }
      </Loaded>
    </section>
  );
}
