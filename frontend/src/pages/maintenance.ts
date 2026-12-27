import type { Schemas } from '../api/client';
import type { Vehicle } from './vehicles';

export type MaintenanceAlert = Schemas['MaintenanceAlert'];
export type CalendarEntry = Schemas['CalendarEntry'];
export type MaintenanceRule = Schemas['MaintenanceRule'];
export type MaintenanceRecord = Schemas['MaintenanceRecord'];

const number = new Intl.NumberFormat('en-US');
export const km = (value: number) => `${number.format(value)} km`;

const dateTime = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric', hour: '2-digit', minute: '2-digit', hour12: false });
const day = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });
const monthTitle = new Intl.DateTimeFormat('en-GB', { month: 'long', year: 'numeric', timeZone: 'UTC' });

/** "13 Nov 2026, 18:40" in the browser's time zone. */
export function formatDateTime(iso: string): string {
  return dateTime.format(new Date(iso));
}

/** "2026-11-26" (a calendar date, no time zone) → "26 Nov 2026". */
export function formatDay(date: string): string {
  return day.format(new Date(`${date}T00:00:00Z`));
}

function pad(value: number): string {
  return String(value).padStart(2, '0');
}

export function isoDate(year: number, monthIndex: number, dayOfMonth: number): string {
  return `${year}-${pad(monthIndex + 1)}-${pad(dayOfMonth)}`;
}

/** Today's date in the browser's time zone, as "YYYY-MM-DD". */
export function today(now = new Date()): string {
  return isoDate(now.getFullYear(), now.getMonth(), now.getDate());
}

export type Month = { year: number; month: number }; // month 0–11

export function monthOf(date: string): Month {
  const [year, month] = date.split('-').map(Number);
  return { year: year!, month: month! - 1 };
}

export function shiftMonth({ year, month }: Month, by: number): Month {
  const index = year * 12 + month + by;
  return { year: Math.floor(index / 12), month: index % 12 };
}

export function monthName({ year, month }: Month): string {
  return monthTitle.format(new Date(Date.UTC(year, month, 1)));
}

/** First and last day of the month, the `from`/`to` of GET /maintenance/calendar. */
export function monthRange({ year, month }: Month): { from: string; to: string } {
  const last = new Date(Date.UTC(year, month + 1, 0)).getUTCDate();
  return { from: isoDate(year, month, 1), to: isoDate(year, month, last) };
}

export type GridDay = { date: string; day: number; inMonth: boolean; weekend: boolean };

/** Weeks (Monday first) covering the whole month, with the neighbouring days greyed out. */
export function monthGrid({ year, month }: Month): GridDay[][] {
  const first = new Date(Date.UTC(year, month, 1));
  const offset = (first.getUTCDay() + 6) % 7; // Monday = 0
  const start = Date.UTC(year, month, 1 - offset);
  const cells = 6 * 7; // Always six weeks, so the calendar keeps its height from month to month.
  const weeks: GridDay[][] = [];
  for (let i = 0; i < cells; i += 1) {
    const d = new Date(start + i * 86_400_000);
    const cell = {
      date: isoDate(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate()),
      day: d.getUTCDate(),
      inMonth: d.getUTCMonth() === month,
      weekend: i % 7 >= 5,
    };
    if (i % 7 === 0) weeks.push([]);
    weeks[weeks.length - 1]!.push(cell);
  }
  return weeks;
}

/** Link from an alert to the M2 form with the vehicle, rule and alert filled in. */
export function recordServiceLink(alert: Pick<MaintenanceAlert, 'id' | 'vehicleId' | 'ruleCode'>): string {
  const query = new URLSearchParams({ vehicleId: alert.vehicleId, rule: alert.ruleCode, alert: alert.id });
  return `/maintenance/records/new?${query.toString()}`;
}

export type ServiceForm = { vehicleId: string; ruleCodes: string[]; odometerKm: string; performedAt: string; cost: string; workshop: string; notes: string };
export type ServiceErrors = Partial<Record<keyof ServiceForm, string>>;

/** Same limits as `NewMaintenanceRecord`; the server repeats them (422 ODOMETER_DECREASED). */
export function validateService(form: ServiceForm, vehicle: Pick<Vehicle, 'odometerKm'> | undefined, now: string): ServiceErrors {
  const errors: ServiceErrors = {};
  if (!form.vehicleId) errors.vehicleId = 'Choose the vehicle.';
  if (form.ruleCodes.length === 0) errors.ruleCodes = 'Tick at least one serviced rule.';
  if (!/^\d+$/.test(form.odometerKm.trim())) errors.odometerKm = 'Enter the odometer reading in km.';
  else if (vehicle && Number(form.odometerKm) < vehicle.odometerKm) errors.odometerKm = `The odometer cannot be lower than ${km(vehicle.odometerKm)}.`;
  if (!form.performedAt) errors.performedAt = 'Enter the service date.';
  else if (form.performedAt > now) errors.performedAt = 'The service date cannot be in the future.';
  else if (Number(form.performedAt.slice(0, 4)) < Number(now.slice(0, 4)) - 5) errors.performedAt = 'This is more than 5 years ago. Check the year.';
  if (form.cost.trim() && !(Number(form.cost) >= 0)) errors.cost = 'Enter a cost of 0 or more.';
  if (form.workshop.length > 120) errors.workshop = 'At most 120 characters.';
  if (form.notes.length > 1000) errors.notes = 'At most 1000 characters.';
  return errors;
}
