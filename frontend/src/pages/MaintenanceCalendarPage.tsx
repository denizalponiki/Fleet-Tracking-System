import { useEffect, useState } from 'react';
import { api } from '../api/client';
import { problemMessage } from '../api/problem';
import { LoadError } from '../components/LoadError';
import { Chip } from '../components/Chip';
import { label } from '../components/labels';
import { PageHeader } from '../components/PageHeader';
import { statusTone } from '../components/status';
import { Plate } from '../components/Plate';
import { formatDay, km, monthGrid, monthName, monthOf, monthRange, shiftMonth, today, type CalendarEntry, type Month } from './maintenance';
import { showLoadingLater } from './useLoad';

const WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];

const ENTRY_TONE = {
  OK: 'bg-green-50 text-green-800',
  DUE_SOON: 'bg-amber-50 text-amber-800',
  DUE: 'bg-red-50 text-red-800',
} as const;

type Load = { state: 'loading' } | { state: 'error'; title: string; detail: string } | { state: 'done'; entries: CalendarEntry[] };

/** US-43 · Screen M3 (Figma): expected services by date; mileage-based dates are estimates. */
export function MaintenanceCalendarPage() {
  const now = today();
  const [month, setMonth] = useState<Month>(() => monthOf(now));
  const [load, setLoad] = useState<Load>({ state: 'loading' });

  useEffect(() => {
    let active = true;
    const cancelLoading = showLoadingLater(() => setLoad({ state: 'loading' }));
    api
      .GET('/maintenance/calendar', { params: { query: monthRange(month) } })
      .then(({ data, error }) => {
        if (!active) return;
        cancelLoading();
        if (Array.isArray(data)) setLoad({ state: 'done', entries: data });
        else setLoad({ state: 'error', ...problemMessage(error, 'The calendar could not be loaded.') });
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
  }, [month]);

  const entries = load.state === 'done' ? load.entries : [];
  const byDate = new Map<string, CalendarEntry[]>();
  for (const entry of entries) byDate.set(entry.expectedDate, [...(byDate.get(entry.expectedDate) ?? []), entry]);
  const range = monthRange(month);
  const shown = entries.filter((e) => e.expectedDate >= range.from && e.expectedDate <= range.to);
  const upcoming = entries.filter((e) => e.expectedDate >= now).slice(0, 5);
  const title = monthName(month);

  return (
    <>
      <PageHeader title="Maintenance calendar" subtitle="Upcoming services by date. Dates of mileage-based rules are estimates." />

      <div className="grid grid-cols-1 items-start gap-6 xl:grid-cols-[minmax(0,1fr)_340px]">
        <section aria-labelledby="month-title" className="rounded-2xl bg-white p-6 shadow-card">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 id="month-title" aria-live="polite" className="text-xl font-bold text-navy">
              {title}
            </h2>
            <div className="flex gap-2">
              <button type="button" aria-label="Previous month" onClick={() => setMonth((m) => shiftMonth(m, -1))} className="rounded-lg border border-line px-3 py-1.5 text-navy hover:bg-tint-100">
                ‹
              </button>
              <button type="button" onClick={() => setMonth(monthOf(now))} className="rounded-lg border border-line px-3 py-1.5 text-sm font-semibold text-navy hover:bg-tint-100">
                Today
              </button>
              <button type="button" aria-label="Next month" onClick={() => setMonth((m) => shiftMonth(m, 1))} className="rounded-lg border border-line px-3 py-1.5 text-navy hover:bg-tint-100">
                ›
              </button>
            </div>
          </div>

          {load.state === 'error' && (
            <div className="mt-4">
              <LoadError title={load.title} detail={load.detail} />
            </div>
          )}

          <table className="mt-4 w-full table-fixed border-separate border-spacing-1.5">
            <caption className="sr-only">Expected services in {title}</caption>
            <thead>
              <tr>
                {WEEKDAYS.map((d, i) => (
                  <th key={d} scope="col" className={`pb-1 text-left text-xs font-medium ${i >= 5 ? 'text-primary' : 'text-slate-500'}`}>
                    {d}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {monthGrid(month).map((week) => (
                <tr key={week[0]!.date}>
                  {week.map((cell) => {
                    const items = cell.inMonth ? (byDate.get(cell.date) ?? []) : [];
                    const isToday = cell.date === now;
                    return (
                      <td
                        key={cell.date}
                        aria-current={isToday ? 'date' : undefined}
                        className={`relative h-14 rounded-lg p-1.5 align-top sm:h-[90px] ${cell.inMonth ? 'bg-field' : ''} ${isToday ? 'ring-2 ring-navy' : ''}`}
                      >
                        <span className={`text-xs font-semibold ${!cell.inMonth ? 'font-normal text-slate-500' : cell.weekend ? 'text-primary' : 'text-navy'}`}>{cell.day}</span>
                        {items.map((e) => (
                          <p key={`${e.vehicleId}-${e.ruleCode}`} data-testid="calendar-entry" className={`mt-1 rounded px-1.5 py-1 text-[11px] leading-tight ${ENTRY_TONE[e.status]}`}>
                            {/* A phone has no room for the text: a mark in the cell, and the details in "Upcoming" below. */}
                            <span aria-hidden="true" className="block h-1.5 rounded-full bg-current sm:hidden" />
                            <span className="sr-only sm:not-sr-only">
                              <span className="mb-1 block">
                                <Plate size="xs" wrap>{e.plate}</Plate>
                              </span>
                              <span className="block">{label(e.ruleCode)}</span>
                              <span className="block">{label(e.status)}</span>
                            </span>
                          </p>
                        ))}
                      </td>
                    );
                  })}
                </tr>
              ))}
            </tbody>
          </table>
          {/* The line keeps its place, so the page does not move while a month is loading. */}
          <p role="status" className="mt-2 min-h-5 text-sm text-slate-600">
            {load.state === 'loading' && 'Loading the calendar…'}
            {load.state === 'done' && shown.length === 0 && `No service is expected in ${title}.`}
          </p>
        </section>

        <aside className="flex flex-col gap-6">
          <section aria-labelledby="upcoming-title" className="rounded-2xl bg-white p-6 shadow-card">
            <h2 id="upcoming-title" className="text-lg font-semibold text-navy">
              Upcoming
            </h2>
            {upcoming.length === 0 ? (
              <p className="mt-3 text-sm text-slate-600">Nothing from today to the end of this month.</p>
            ) : (
              <ul className="mt-3 flex flex-col gap-3">
                {upcoming.map((e) => (
                  <li key={`${e.vehicleId}-${e.ruleCode}`} className="rounded-xl bg-field p-4">
                    <div className="flex items-center justify-between gap-2">
                      <Plate>{e.plate}</Plate>
                      <Chip tone={statusTone(e.status)}>{label(e.status)}</Chip>
                    </div>
                    <p className="mt-1 text-sm font-medium text-slate-800">
                      {label(e.ruleCode)} · {formatDay(e.expectedDate)}
                      {e.expectedKm != null && ` · at ${km(e.expectedKm)}`}
                    </p>
                    <p className="mt-1 text-xs text-slate-500">{e.estimated ? 'Estimated from mileage' : 'Date-based rule'}</p>
                  </li>
                ))}
              </ul>
            )}
          </section>
          <section aria-labelledby="legend-title" className="rounded-2xl bg-white p-6 shadow-card">
            <h2 id="legend-title" className="text-lg font-semibold text-navy">
              Legend
            </h2>
            <dl className="mt-3 flex flex-col gap-3 text-sm text-slate-700">
              {(
                [
                  ['DUE_SOON', 'within the warning threshold'],
                  ['DUE', 'service is due or overdue'],
                  ['OK', 'threshold still far away'],
                ] as const
              ).map(([status, text]) => (
                <div key={status} className="flex items-center gap-3">
                  <dt>
                    <Chip tone={statusTone(status)}>{label(status)}</Chip>
                  </dt>
                  <dd>{text}</dd>
                </div>
              ))}
            </dl>
          </section>
        </aside>
      </div>
    </>
  );
}
