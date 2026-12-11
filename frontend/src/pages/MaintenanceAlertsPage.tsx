import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api/client';
import { problemMessage } from '../api/problem';
import { useAuth } from '../auth/useAuth';
import { Banner } from '../components/Banner';
import { Chip } from '../components/Chip';
import { Icon, type IconName } from '../components/Icon';
import { PageHeader } from '../components/PageHeader';
import { statusTone } from '../components/status';
import { useOpenAlerts } from '../maintenance/openAlerts';
import { formatDateTime, km, recordServiceLink, type MaintenanceAlert } from './maintenance';

type Tab = 'OPEN' | 'RESOLVED';
type Load = { state: 'loading' } | { state: 'error'; title: string; detail: string } | { state: 'done'; alerts: MaintenanceAlert[]; total: number };

const PAGE_SIZE = 100;

function SummaryCard({ icon, tone, title, value, note }: { icon: IconName; tone: string; title: string; value: number; note: string }) {
  return (
    <div className="flex flex-col gap-2 rounded-2xl bg-white p-5 shadow-card">
      <div className="flex items-center gap-3">
        <span className={`flex h-9 w-9 items-center justify-center rounded-lg ${tone}`}>
          <Icon name={icon} size={18} />
        </span>
        <h2 className="text-[15px] font-medium text-slate-800">{title}</h2>
      </div>
      <p className="text-4xl font-bold text-navy">{value}</p>
      <p className="text-[13px] text-slate-600">{note}</p>
    </div>
  );
}

/** US-43 · Screen M1 (Figma): open alerts with a summary, and the resolved history. */
export function MaintenanceAlertsPage() {
  const { user } = useAuth();
  const { count, refresh } = useOpenAlerts();
  const [tab, setTab] = useState<Tab>('OPEN');
  const [load, setLoad] = useState<Load>({ state: 'loading' });
  const canRecord = user?.role === 'MAINTENANCE_OFFICER';

  // A new poll result means the open list may have changed: reload it with the count.
  const openCount = tab === 'OPEN' ? count : null;
  useEffect(() => {
    let active = true;
    setLoad({ state: 'loading' });
    api
      .GET('/maintenance/alerts', { params: { query: { status: tab, size: PAGE_SIZE } } })
      .then(({ data, error }) => {
        if (!active) return;
        if (data) setLoad({ state: 'done', alerts: data.content, total: data.page.totalElements });
        else setLoad({ state: 'error', ...problemMessage(error, 'The alerts could not be loaded.') });
      })
      .catch(() => active && setLoad({ state: 'error', title: 'Server not reachable', detail: 'Check your connection and try again.' }));
    return () => {
      active = false;
    };
  }, [tab, openCount]);

  // Opening the page counts as "opening the application" for the badge too.
  useEffect(refresh, [refresh]);

  const alerts = load.state === 'done' ? load.alerts : [];
  const due = alerts.filter((a) => a.level === 'DUE');
  const dueSoon = alerts.filter((a) => a.level === 'DUE_SOON');
  const duePlates = [...new Set(due.map((a) => a.plate))];

  return (
    <>
      <PageHeader title="Maintenance alerts" subtitle="Alerts are raised automatically from mileage and dates. Record the service to resolve an alert." />

      {tab === 'OPEN' && load.state === 'done' && (
        <div className="mt-6 grid grid-cols-1 gap-6 md:grid-cols-3">
          <SummaryCard
            icon="bell"
            tone="bg-red-50 text-red-600"
            title="Open alerts"
            value={load.total}
            note={`${due.length} DUE · ${dueSoon.length} DUE_SOON`}
          />
          <SummaryCard
            icon="car"
            tone="bg-amber-50 text-amber-700"
            title="Service due"
            value={duePlates.length}
            note={duePlates.length ? duePlates.join(', ') : 'No vehicle is due'}
          />
          <SummaryCard icon="calendar" tone="bg-tint-100 text-primary" title="Due soon" value={dueSoon.length} note="Within the warning threshold" />
        </div>
      )}

      <div role="group" aria-label="Alert status" className="mt-6 flex w-fit gap-1 rounded-xl bg-tint-100 p-1">
        {(['OPEN', 'RESOLVED'] as const).map((value) => (
          <button
            key={value}
            type="button"
            aria-pressed={tab === value}
            onClick={() => setTab(value)}
            className={`rounded-lg px-4 py-2 text-sm ${tab === value ? 'bg-white font-semibold text-navy shadow-sm' : 'text-slate-700 hover:bg-white/60'}`}
          >
            {value === 'OPEN' ? `Open${load.state === 'done' && tab === 'OPEN' ? ` (${load.total})` : ''}` : 'Resolved'}
          </button>
        ))}
      </div>

      {load.state === 'loading' && (
        <p role="status" className="mt-6 text-sm text-slate-600">
          Loading alerts…
        </p>
      )}
      {load.state === 'error' && (
        <div className="mt-6 max-w-[720px]">
          <Banner tone="danger" title={load.title}>
            {load.detail}
          </Banner>
        </div>
      )}

      {load.state === 'done' &&
        (alerts.length === 0 ? (
          <p className="mt-6 rounded-2xl bg-white p-6 text-[15px] text-slate-700 shadow-card">
            {tab === 'OPEN' ? 'No open alerts. Every vehicle is within its service intervals.' : 'No resolved alerts yet.'}
          </p>
        ) : (
          <div className="mt-6 overflow-x-auto rounded-2xl bg-white shadow-card">
            <table className="w-full min-w-[860px] text-left text-sm">
              <thead className="bg-tint-100 text-xs uppercase tracking-wide text-navy">
                <tr>
                  <th scope="col" className="px-6 py-3">Vehicle</th>
                  <th scope="col" className="px-4 py-3">Rule</th>
                  <th scope="col" className="px-4 py-3">Level</th>
                  <th scope="col" className="px-4 py-3">Message</th>
                  <th scope="col" className="px-4 py-3">{tab === 'OPEN' ? 'Raised' : 'Resolved'}</th>
                  {tab === 'OPEN' && canRecord && (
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
                      {alert.plate}
                    </th>
                    <td className="px-4 py-4">{alert.ruleCode}</td>
                    <td className="px-4 py-4">
                      <Chip tone={statusTone(alert.level)}>{alert.level}</Chip>
                    </td>
                    <td className="px-4 py-4 text-slate-800">{alert.message}</td>
                    <td className="whitespace-nowrap px-4 py-4 text-slate-700">
                      {formatDateTime(tab === 'RESOLVED' && alert.resolvedAt ? alert.resolvedAt : alert.createdAt)}
                      {alert.odometerKmAtAlert != null && <span className="block text-xs text-slate-500">at {km(alert.odometerKmAtAlert)}</span>}
                    </td>
                    {tab === 'OPEN' && canRecord && (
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
