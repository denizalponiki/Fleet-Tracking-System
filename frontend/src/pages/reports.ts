import type { Schemas } from '../api/client';
import { formatDay, monthOf, monthRange, shiftMonth, today } from './maintenance';

export type FleetSummary = Schemas['FleetSummary'];
export type CostReport = Schemas['CostReport'];
export type CarbonReport = Schemas['CarbonReport'];
export type UtilizationReport = Schemas['UtilizationReport'];

/** Inclusive calendar dates, the `from`/`to` of every GET /reports/* call. */
export type Period = { from: string; to: string };

export const REPORT_TABS = [
  { label: 'Cost', to: '/reports/cost' },
  { label: 'Carbon footprint', to: '/reports/carbon' },
  { label: 'Utilisation', to: '/reports/utilization' },
] as const;

const whole = new Intl.NumberFormat('en-US', { maximumFractionDigits: 0 });
const twoDecimals = new Intl.NumberFormat('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const oneDecimal = new Intl.NumberFormat('en-US', { minimumFractionDigits: 1, maximumFractionDigits: 1 });

export const integer = (value: number) => whole.format(value);
export const decimal = (value: number) => twoDecimals.format(value);
export const hours = (value: number) => oneDecimal.format(value);
export const percent = (value: number) => `${oneDecimal.format(value)}%`;
/** A ratio that the API leaves empty when the vehicle has no km. */
export const decimalOrDash = (value: number | null | undefined) => (value == null ? '—' : decimal(value));

export function sum<T>(items: readonly T[], pick: (item: T) => number): number {
  return items.reduce((total, item) => total + pick(item), 0);
}

/** `null` when there is no distance, so the page shows a dash instead of dividing by zero. */
export function perKm(total: number, distanceKm: number): number | null {
  return distanceKm > 0 ? total / distanceKm : null;
}

function addDays(date: string, days: number): string {
  return new Date(Date.parse(`${date}T00:00:00Z`) + days * 86_400_000).toISOString().slice(0, 10);
}

export type Preset = { label: string; period: Period };

/** Quick choices. "This month" ends today, so days that have not happened yet do not lower the utilisation. */
export function presets(now = today()): Preset[] {
  return [
    { label: 'This month', period: { from: monthRange(monthOf(now)).from, to: now } },
    { label: 'Last month', period: monthRange(shiftMonth(monthOf(now), -1)) },
    { label: 'Last 30 days', period: { from: addDays(now, -29), to: now } },
  ];
}

function isDate(value: string | null): value is string {
  if (!value || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const time = Date.parse(`${value}T00:00:00Z`);
  return !Number.isNaN(time) && new Date(time).toISOString().startsWith(value);
}

export type PeriodErrors = Partial<Record<keyof Period, string>>;

export function validatePeriod({ from, to }: Period): PeriodErrors {
  const errors: PeriodErrors = {};
  if (!isDate(from)) errors.from = 'Enter the start date.';
  if (!isDate(to)) errors.to = 'Enter the end date.';
  if (!errors.from && !errors.to && to < from) errors.to = 'The end date cannot be before the start date.';
  return errors;
}

/** The period is kept in the URL, so it survives a tab change and can be shared; anything invalid falls back to this month. */
export function periodFromQuery(query: URLSearchParams, now = today()): Period {
  const period = { from: query.get('from') ?? '', to: query.get('to') ?? '' };
  return Object.keys(validatePeriod(period)).length === 0 ? period : presets(now)[0]!.period;
}

export function periodText({ from, to }: Period): string {
  return from === to ? formatDay(from) : `${formatDay(from)} – ${formatDay(to)}`;
}

/** File name chosen by the server (ADR-006), or the documented pattern when the header is missing. */
export function csvFileName(disposition: string | null, report: string, { from, to }: Period): string {
  const match = disposition?.match(/filename="?([^";]+)"?/i);
  return match?.[1] ?? `fleetsync-${report}-${from}_${to}.csv`;
}

export function saveFile(blob: Blob, name: string): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = name;
  link.click();
  // Released a little later, because some browsers read the file only after the click has returned.
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
