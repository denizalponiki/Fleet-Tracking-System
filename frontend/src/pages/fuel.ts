import type { Schemas } from '../api/client';
import { label } from '../components/labels';
import type { Vehicle } from './vehicles';

export type FuelReceipt = Schemas['FuelReceipt'];
export type FuelAnomaly = Schemas['FuelAnomaly'];

export type FuelForm = {
  vehicleId: string;
  liters: string;
  totalPrice: string;
  odometerKm: string;
  fullTank: boolean;
  station: string;
  filledAt: string; // datetime-local
};
export type FuelErrors = Partial<Record<keyof FuelForm, string>>;

const YEAR_MS = 365 * 24 * 60 * 60 * 1000;

function positive(text: string): boolean {
  const value = Number(text.replace(',', '.'));
  return text.trim() !== '' && Number.isFinite(value) && value > 0;
}

export function toNumber(text: string): number {
  return Number(text.replace(',', '.'));
}

/**
 * The limits of `NewFuelReceipt`. The tank check is only a hint here: the server answers
 * 422 FUEL_EXCEEDS_TANK with its own message, which the demo shows on purpose.
 */
export function validateFuel(form: FuelForm, now: string): FuelErrors {
  const errors: FuelErrors = {};
  if (!form.vehicleId) errors.vehicleId = 'Choose the vehicle.';
  if (!positive(form.liters)) errors.liters = 'Enter the litres, more than 0.';
  if (!positive(form.totalPrice)) errors.totalPrice = 'Enter the total amount, more than 0.';
  if (!/^\d+$/.test(form.odometerKm.trim())) errors.odometerKm = 'Enter the odometer reading in km.';
  if (form.station.length > 120) errors.station = 'At most 120 characters.';
  if (!form.filledAt) errors.filledAt = 'Enter the date and time of the fill-up.';
  else if (form.filledAt > now) errors.filledAt = 'The fill-up cannot be in the future.';
  else if (new Date(now).getTime() - new Date(form.filledAt).getTime() > YEAR_MS) errors.filledAt = 'This is more than a year ago. Check the date.';
  return errors;
}

const money = new Intl.NumberFormat('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const litres = new Intl.NumberFormat('en-US', { maximumFractionDigits: 2 });

export const formatTry = (value: number) => `${money.format(value)} TRY`;
export const formatLitres = (value: number) => `${litres.format(value)} L`;

/** "now" as a datetime-local value in the browser's time zone, e.g. "2026-12-12T09:30". */
export function nowLocal(date = new Date()): string {
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}

/** Why the server flagged a receipt, in plain language. */
export function anomalyDetail(anomaly: FuelAnomaly): string {
  if (anomaly.type === 'CONSUMPTION_SPIKE') {
    if (anomaly.measuredLPer100Km == null) return "Consumption is more than 25% above the vehicle's average.";
    const baseline = anomaly.baselineLPer100Km != null ? ` against an average of ${litres.format(anomaly.baselineLPer100Km)} L/100 km` : '';
    const deviation = anomaly.deviationPercent != null ? ` (+${litres.format(anomaly.deviationPercent)}%)` : '';
    return `${litres.format(anomaly.measuredLPer100Km)} L/100 km${baseline}${deviation}.`;
  }
  return 'This receipt is not inside any reservation of the vehicle.';
}

/** The same text for the driver who has just saved the receipt. */
export function anomalyText(anomaly: FuelAnomaly): string {
  return `${anomalyDetail(anomaly)} The fleet manager can see it in the fuel history.`;
}

/** "06 FS 102 · Minibus · tank 90 L" */
export function vehicleOption(vehicle: Vehicle): string {
  return `${vehicle.plate} · ${label(vehicle.type)} · tank ${formatLitres(vehicle.tankCapacityLiters)}`;
}
