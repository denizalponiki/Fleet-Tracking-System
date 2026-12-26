import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api/client';
import { problemMessage } from '../api/problem';
import { useAuth } from '../auth/useAuth';
import { LoadError } from '../components/LoadError';
import { Chip } from '../components/Chip';
import { Icon, type IconName } from '../components/Icon';
import { label } from '../components/labels';
import { PageHeader } from '../components/PageHeader';
import { statusTone } from '../components/status';
import { Plate, PlateText } from '../components/Plate';
import { useOpenAlerts } from '../maintenance/openAlerts';
import { formatDateTime, km, recordServiceLink, type MaintenanceAlert } from './maintenance';
import { showLoadingLater } from './useLoad';

type Tab = 'OPEN' | 'RESOLVED';
type Load = { state: 'loading' } | { state: 'error'; title: string; detail: string } | { state: 'done'; tab: Tab; alerts: MaintenanceAlert[]; total: number };

const PAGE_SIZE = 100;

function SummaryCard({ icon, title, value, note }: { icon: IconName; title: string; value: number; note: string }) {
  return (
    <div className="flex flex-col gap-2 rounded-2xl bg-white p-5 shadow-card">
      <div className="flex items-center gap-3">
        <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-tint-100 text-primary">
          <Icon name={icon} size={18} />
        </span>
        <h2 className="text-[15px] font-medium text-slate-800">{title}</h2>
      </div>
      <p className="text-4xl font-bold text-navy">{value}</p>
      <p className="text-[13px] text-slate-600">
        <PlateText>{note}</PlateText>
      </p>
    </div>
  );
}

/** US-43 · Screen M1 (Figma): open alerts with a summary, and the resolved history. */
export function MaintenanceAlertsPage() {
  const { user } = useAuth();
  const { count, refresh } = useOpenAlerts();
  const [tab, setTab] = useState<Tab>('OPEN');
  const [load, setLoad] = useState<Load>({ state: 'loading' });
  // The summary stays on the page while the resolved list is open, so the tabs do not move under the pointer.
  const [open, setOpen] = useState<{ alerts: MaintenanceAlert[]; total: number } | null>(null);
  const canRecord = user?.role === 'MAINTENANCE_OFFICER';

  // A new poll result means the open list may have changed: reload it with the count.
  const openCount = tab === 'OPEN' ? count : null;
  useEffect(() => {
    let active = true;
    const cancelLoading = showLoadingLater(() => setLoad({ state: 'loading' }));
    api
      .GET('/maintenance/alerts', { params: { query: { status: tab, size: PAGE_SIZE } } })
      .then(({ data, error }) => {
        if (!active) return;
        cancelLoading();
        if (data) {
          const next = { alerts: data.content, total: data.page.totalElements };
          setLoad({ state: 'done', tab, ...next });
          if (tab === 'OPEN') setOpen(next);
        }
        else setLoad({ state: 'error', ...problemMessage(error, 'The alerts could not be loaded.') });
      })
      .catch(() => {
        if (!active) return;
        cancelLoading();
        setLoad({ state: 'error', title: 'Server not reachable', detail: 'Check your connection and try again.' });
      });
    return () => {
      active = false;
      cancelLoading();
    };
  }, [tab, openCount]);

  // Opening the page counts as "opening the application" for the badge too.
  useEffect(refresh, [refresh]);

  const alerts = load.state === 'done' ? load.alerts : [];
  const openAlerts = open?.alerts ?? [];
  const due = openAlerts.filter((a) => a.level === 'DUE');
  const dueSoon = openAlerts.filter((a) => a.level === 'DUE_SOON');
  const duePlates = [...new Set(due.map((a) => a.plate))];

  return (
    <>
      <PageHeader title="Maintenance alerts" subtitle="Alerts are raised automatically from mileage and dates. Record the service to resolve an alert." />

      {open && (
        <div className="grid grid-cols-1 gap-6 md:grid-cols-3">
          <SummaryCard
            icon="bell"
            title="Open alerts"
            value={open.total}
            note={`${due.length} due · ${dueSoon.length} due soon`}
          />
          <SummaryCard
            icon="car"
            title="Service due"
            value={duePlates.length}
            note={duePlates.length ? duePlates.join('  ') : 'No vehicle is due'}
          />
          <SummaryCard icon="calendar" title="Due soon" value={dueSoon.length} note="Within the warning threshold" />
        </div>
      )}

      <div role="group" aria-label="Alert status" className="flex w-fit gap-1 rounded-xl bg-tint-100 p-1">
        {(['OPEN', 'RESOLVED'] as const).map((value) => (
          <button
            key={value}
            type="button"
            aria-pressed={tab === value}
            onClick={() => setTab(value)}
            className={`rounded-lg px-4 py-2 text-sm ${tab === value ? 'bg-white font-semibold text-navy shadow-sm' : 'text-slate-700 hover:bg-white/60'}`}
          >
            {value === 'OPEN' ? `Open${open ? ` (${open.total})` : ''}` : 'Resolved'}
          </button>
        ))}
      </div>

      {load.state === 'loading' && (
        <p role="status" className="text-sm text-slate-600">
          Loading alerts…
        </p>
      )}
      {load.state === 'error' && (
        <div className="max-w-[720px]">
          <LoadError title={load.title} detail={load.detail} />
        </div>
      )}

      {load.state === 'done' &&
        (alerts.length === 0 ? (
          <p className="rounded-2xl bg-white p-6 text-[15px] text-slate-700 shadow-card">
            {load.tab === 'OPEN' ? 'No open alerts. Every vehicle is within its service intervals.' : 'No resolved alerts yet.'}
          </p>
        ) : (
          <div role="region" aria-label="Alert list" tabIndex={0} className="relative overflow-x-auto rounded-2xl bg-white shadow-card">
            <table className="w-full min-w-[860px] text-left text-sm">
              <thead className="bg-tint-100 text-xs uppercase tracking-wide text-navy">
                <tr>
                  <th scope="col" className="px-6 py-3">Vehicle</th>
                  <th scope="col" className="px-4 py-3">Rule</th>
                  <th scope="col" className="px-4 py-3">Level</th>
                  <th scope="col" className="px-4 py-3">Message</th>
                  <th scope="col" className="px-4 py-3">{load.tab === 'OPEN' ? 'Raised' : 'Resolved'}</th>
                  {load.tab === 'OPEN' && canRecord && (
                    <th scope="col" className="px-4 py-3">
                      Action
                    </th>
                  )}
                </tr>
              </thead>
              <tbody>
                {alerts.map((alert) => (
                  <tr key={alert.id} data-testid="alert-row" className="border-t border-line align-middle">
                    <th scope="row" className="whitespace-nowrap px-6 py-4 font-semibold text-navy">
                      <Plate>{alert.plate}</Plate>
                    </th>
                    <td className="px-4 py-4">{label(alert.ruleCode)}</td>
                    <td className="px-4 py-4">
                      <Chip tone={statusTone(alert.level)}>{label(alert.level)}</Chip>
                    </td>
                    <td className="px-4 py-4 text-slate-800">
                      <PlateText>{alert.message}</PlateText>
                    </td>
                    <td className="whitespace-nowrap px-4 py-4 text-slate-700">
                      {formatDateTime(load.tab === 'RESOLVED' && alert.resolvedAt ? alert.resolvedAt : alert.createdAt)}
                      {alert.odometerKmAtAlert != null && <span className="block text-xs text-slate-500">at {km(alert.odometerKmAtAlert)}</span>}
                    </td>
                    {load.tab === 'OPEN' && canRecord && (
                      <td className="px-4 py-4">
                        <Link
                          to={recordServiceLink(alert)}
                          className={`inline-flex whitespace-nowrap rounded-[10px] px-4 py-2.5 text-sm font-semibold ${
                            alert.level === 'DUE' ? 'bg-primary text-white hover:bg-primary-dark' : 'border border-tint-300 text-navy hover:bg-tint-100'
                          }`}
                        >
                          Record service<span className="sr-only"> for {alert.plate}</span>
                        </Link>
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ))}
    </>
  );
}
