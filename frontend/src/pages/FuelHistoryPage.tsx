import { useCallback } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { api } from '../api/client';
import { Chip } from '../components/Chip';
import { label } from '../components/labels';
import { PageHeader } from '../components/PageHeader';
import { Select } from '../components/Select';
import { Plate } from '../components/Plate';
import { anomalyDetail } from './fuel';
import { FuelHistory } from './FuelHistory';
import { formatDateTime } from './maintenance';
import { Loaded, PeriodPicker } from './ReportParts';
import type { Period } from './reports';
import { useLoad } from './useLoad';
import { usePeriod } from './usePeriod';
import { vehicleSummary } from './vehicles';

const loadVehicles = () => api.GET('/vehicles', { params: { query: { size: 100 } } });

/** Flagged receipts of the whole fleet (US-31), each with a link to the history of its vehicle. */
function FlaggedReceipts({ period }: { period: Period }) {
  const request = useCallback(() => api.GET('/fuel/anomalies', { params: { query: period } }), [period]);
  const load = useLoad(request, 'The flagged receipts could not be loaded.');
  return (
    <section aria-labelledby="flagged-title" className="rounded-2xl bg-white p-6 shadow-card">
      <h2 id="flagged-title" className="text-lg font-semibold text-navy">
        Flagged receipts
      </h2>
      <div className="mt-3">
        <Loaded load={load} what="the flagged receipts">
          {(anomalies) =>
            anomalies.length === 0 ? (
              <p className="text-sm text-slate-600">No fuel anomaly in this period.</p>
            ) : (
              <ul className="grid grid-cols-1 gap-3 lg:grid-cols-2">
                {anomalies.map((a) => (
                  <li key={`${a.receiptId}-${a.type}`} className="rounded-xl bg-amber-50 p-4">
                    <div className="flex flex-wrap items-center gap-2">
                      <Link
                        to={{ search: `?${new URLSearchParams({ ...period, vehicleId: a.vehicleId }).toString()}` }}
                        className="font-semibold text-navy underline-offset-2 hover:underline"
                      >
                        <Plate>{a.plate}</Plate>
                      </Link>
                      <Chip tone="warning">{label(a.type)}</Chip>
                    </div>
                    <p className="mt-1 text-[13px] text-slate-800">{anomalyDetail(a)}</p>
                    <p className="mt-1 text-xs text-slate-600">Detected {formatDateTime(a.detectedAt)}</p>
                  </li>
                ))}
              </ul>
            )
          }
        </Loaded>
      </div>
    </section>
  );
}

/** US-44 AC2: the fleet manager opens the fuel history of a vehicle and sees which receipts are flagged. */
export function FuelHistoryPage() {
  const { period, setPeriod } = usePeriod();
  const [query, setQuery] = useSearchParams();
  const vehicles = useLoad(loadVehicles, 'The vehicles could not be loaded.');
  const vehicleId = query.get('vehicleId') ?? '';

  function select(id: string) {
    setQuery({ ...period, ...(id ? { vehicleId: id } : {}) });
  }

  return (
    <>
      <PageHeader title="Fuel history" subtitle="Fuel receipts of a vehicle, with abnormal consumption and receipts outside a reservation marked." />
      <PeriodPicker key={`${period.from}_${period.to}`} period={period} onChange={setPeriod} />
      <FlaggedReceipts period={period} />
      <Loaded load={vehicles} what="vehicles">
        {({ content }) => {
          const vehicle = content.find((v) => v.id === vehicleId);
          return (
            <>
              <Select label="Vehicle" className="w-full max-w-[440px]" value={vehicle ? vehicleId : ''} onChange={(e) => select(e.target.value)}>
                <option value="">Select a vehicle…</option>
                {content.map((v) => (
                  <option key={v.id} value={v.id}>
                    {v.plate} · {vehicleSummary(v)}
                  </option>
                ))}
              </Select>
              {vehicle && <FuelHistory key={vehicle.id} vehicleId={vehicle.id} plate={vehicle.plate} period={period} showRecorder />}
            </>
          );
        }}
      </Loaded>
    </>
  );
}
