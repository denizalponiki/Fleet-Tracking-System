import { useCallback, type ReactNode } from 'react';
import { api } from '../api/client';
import { Chip, type ChipTone } from '../components/Chip';
import { label } from '../components/labels';
import { Plate } from '../components/Plate';
import { formatTry } from './fuel';
import type { DamageSeverity } from './handover';
import { formatDateTime, formatDay, km } from './maintenance';
import { Loaded } from './ReportParts';
import { useLoad } from './useLoad';

const SEVERITY_TONE: Record<DamageSeverity, ChipTone> = { MINOR: 'neutral', MODERATE: 'warning', SEVERE: 'danger' };

function HistoryCard({ id, title, plate, children }: { id: string; title: string; plate: string; children: ReactNode }) {
  return (
    <section aria-labelledby={id} className="rounded-2xl bg-white p-6 shadow-card">
      <h2 id={id} className="flex flex-wrap items-center gap-2.5 text-lg font-semibold text-navy">
        {title} <Plate>{plate}</Plate>
      </h2>
      {children}
    </section>
  );
}

const LIST = 'mt-4 flex flex-col divide-y divide-line/60';
const NOTE = 'mt-1 text-sm text-slate-700 [overflow-wrap:anywhere]';

/** US-28 AC2: every damage of the vehicle, also the ones from a return checklist. The server sends the newest first. */
export function DamageHistory({ vehicleId, plate }: { vehicleId: string; plate: string }) {
  const request = useCallback(() => api.GET('/vehicles/{vehicleId}/damage-reports', { params: { path: { vehicleId } } }), [vehicleId]);
  const load = useLoad(request, 'The damage history could not be loaded.');
  return (
    <HistoryCard id="damage-history-title" title="Damage history" plate={plate}>
      <Loaded load={load} what="the damage history" className="mt-3">
        {(reports) =>
          reports.length === 0 ? (
            <p className="mt-2 text-sm text-slate-600">No damage reported.</p>
          ) : (
            <ul className={LIST}>
              {reports.map((r) => (
                <li key={r.id} data-testid="damage" className="py-3.5 first:pt-0 last:pb-0">
                  <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                    <p className="font-semibold text-slate-900">{label(r.area)}</p>
                    <Chip tone={SEVERITY_TONE[r.severity]}>{label(r.severity)}</Chip>
                  </div>
                  <p className={NOTE}>{r.description}</p>
                  <p className="mt-1 text-xs text-slate-600">
                    {formatDateTime(r.reportedAt)} · {r.reportedBy.fullName}
                  </p>
                </li>
              ))}
            </ul>
          )
        }
      </Loaded>
    </HistoryCard>
  );
}

/** US-17: the services of the vehicle, newest first. */
export function MaintenanceHistory({ vehicleId, plate }: { vehicleId: string; plate: string }) {
  const request = useCallback(() => api.GET('/vehicles/{vehicleId}/maintenance-records', { params: { path: { vehicleId } } }), [vehicleId]);
  const load = useLoad(request, 'The service history could not be loaded.');
  return (
    <HistoryCard id="service-history-title" title="Service history" plate={plate}>
      <Loaded load={load} what="the service history" className="mt-3">
        {(records) =>
          records.length === 0 ? (
            <p className="mt-2 text-sm text-slate-600">No service recorded.</p>
          ) : (
            <ul className={LIST}>
              {records.map((r) => (
                <li key={r.id} data-testid="service" className="py-3.5 first:pt-0 last:pb-0">
                  <div className="flex flex-wrap items-baseline justify-between gap-x-3">
                    <p className="font-semibold text-slate-900">{r.ruleCodes.map(label).join(', ')}</p>
                    {r.cost != null && <p className="text-sm tabular-nums text-slate-800">{formatTry(r.cost)}</p>}
                  </div>
                  {r.notes && <p className={NOTE}>{r.notes}</p>}
                  <p className="mt-1 text-xs text-slate-600 [overflow-wrap:anywhere]">
                    {[formatDay(r.performedAt), km(r.odometerKm), r.workshop, r.recordedBy.fullName].filter(Boolean).join(' · ')}
                  </p>
                </li>
              ))}
            </ul>
          )
        }
      </Loaded>
    </HistoryCard>
  );
}
