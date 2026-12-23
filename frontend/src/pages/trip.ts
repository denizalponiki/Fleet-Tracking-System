import type { Schemas } from '../api/client';
import { nowLocal } from './fuel';

export type Location = Schemas['Location'];
export type RecommendationResult = Schemas['RecommendationResult'];
export type VehicleOption = Schemas['VehicleOption'];
export type BlockedVehicle = Schemas['BlockedVehicle'];
export type Reservation = Schemas['Reservation'];

/** Values of the S2 form as the inputs hold them (datetime-local strings, numbers as text). */
export type TripForm = {
  destinationId: string;
  startAt: string;
  endAt: string;
  seats: string;
  estimatedKm: string;
  purpose: string;
  allowRideSharing: boolean;
};

export type TripField = Exclude<keyof TripForm, 'allowRideSharing'>;
export type TripErrors = Partial<Record<TripField, string>>;

export const EMPTY_TRIP: TripForm = {
  destinationId: '',
  startAt: '',
  endAt: '',
  seats: '',
  estimatedKm: '',
  purpose: '',
  allowRideSharing: true,
};

/** Steps of the trip journey shown at the top of S2–S4 (Figma). */
export const TRIP_STEPS = ['Request', 'Recommendation', 'Reserved', 'Pickup', 'Return'] as const;

const MAX_TRIP_DAYS = 14;
const DAY_MS = 24 * 60 * 60 * 1000;
/** Time to fill in the form for a trip that leaves right now. */
const GRACE_MS = 15 * 60 * 1000;
const MAX_AHEAD_MS = 365 * DAY_MS;

/** The current quarter hour. A field counts its 15-minute steps from `min`, so it must be a quarter itself. */
export function currentQuarter(now = nowLocal()): string {
  const minutes = Number(now.slice(14, 16));
  return now.slice(0, 14) + pad(minutes - (minutes % 15));
}

/** The server takes any date, so a wrong day or year is caught here. `null` when the departure is fine. */
export function departureError(local: string, now = nowLocal()): string | null {
  const ahead = new Date(local).getTime() - new Date(now).getTime();
  if (ahead < -GRACE_MS) return 'This time has already passed.';
  // Also true for a date that the browser cannot read, such as a year with six digits.
  if (!(ahead <= MAX_AHEAD_MS)) return 'Choose a date within the next 12 months.';
  return null;
}

function inRange(text: string, min: number, max: number): boolean {
  if (!/^\d+$/.test(text.trim())) return false;
  const value = Number(text);
  return value >= min && value <= max;
}

/** The limits of `NewReservation` in docs/openapi.yaml, plus dates and distances that cannot be right. */
export function validateTrip(form: TripForm, oneWayKm = 0, now = nowLocal()): TripErrors {
  const errors: TripErrors = {};
  if (!form.destinationId) errors.destinationId = 'Choose a destination.';
  if (!form.startAt) errors.startAt = 'Enter the start date and time.';
  else {
    const problem = departureError(form.startAt, now);
    if (problem) errors.startAt = problem;
  }
  if (!form.endAt) errors.endAt = 'Enter the end date and time.';
  if (form.startAt && form.endAt) {
    const length = new Date(form.endAt).getTime() - new Date(form.startAt).getTime();
    if (length <= 0) errors.endAt = 'The end must be after the start.';
    else if (length > MAX_TRIP_DAYS * DAY_MS) errors.endAt = 'The trip can last at most 14 days.';
  }
  if (!inRange(form.seats, 1, 60)) errors.seats = 'Enter 1–60 seats, driver included.';
  if (!inRange(form.estimatedKm, 1, 5000)) errors.estimatedKm = 'Enter a distance between 1 and 5000 km.';
  else if (Number(form.estimatedKm) < oneWayKm) errors.estimatedKm = `The destination alone is ${oneWayKm} km away; enter the round trip.`;
  const purpose = form.purpose.trim().length;
  if (purpose < 3 || purpose > 200) errors.purpose = 'Describe the purpose in 3–200 characters.';
  return errors;
}

function pad(value: number): string {
  return String(value).padStart(2, '0');
}

/** "2026-11-12T08:00" (datetime-local, browser time zone) → "2026-11-12T08:00:00+03:00". */
export function toOffsetIso(local: string): string {
  const date = new Date(local);
  const offset = -date.getTimezoneOffset();
  const sign = offset >= 0 ? '+' : '-';
  const abs = Math.abs(offset);
  return `${local.length === 16 ? `${local}:00` : local}${sign}${pad(Math.floor(abs / 60))}:${pad(abs % 60)}`;
}

const shortDate = new Intl.DateTimeFormat('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit', hour12: false });

/** "12 Nov, 08:00 → 13 Nov, 19:00" */
export function formatRange(startAt: string, endAt: string): string {
  return `${shortDate.format(new Date(startAt))} → ${shortDate.format(new Date(endAt))}`;
}

/** "Konya Campus (Konya · 200 km from base)" */
export function locationLabel(location: Location): string {
  return `${location.name} (${location.city} · ${location.distanceKmFromBase} km from base)`;
}

/** Round trip suggested when a destination is chosen; the user can still change it. */
export function suggestedKm(location: Location): string {
  return String(location.distanceKmFromBase * 2);
}
