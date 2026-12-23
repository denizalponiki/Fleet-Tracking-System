import type { Schemas } from '../api/client';
import { label } from '../components/labels';

export type Vehicle = Schemas['Vehicle'];
export type VehicleStatus = Schemas['VehicleStatus'];
export type MaintenanceSummary = Schemas['MaintenanceSummary'];

/** Filter tabs of screen F2, in the Figma order. `null` shows every vehicle. */
export const STATUS_TABS: { label: string; status: VehicleStatus | null }[] = [
  { label: 'All', status: null },
  { label: 'Available', status: 'AVAILABLE' },
  { label: 'In use', status: 'IN_USE' },
  { label: 'In maintenance', status: 'IN_MAINTENANCE' },
  { label: 'Out of service', status: 'OUT_OF_SERVICE' },
];

/** Largest page the API allows (docs/openapi.yaml, parameter `size`). */
export const PAGE_SIZE = 100;

const number = new Intl.NumberFormat('en-US');

export function formatKm(km: number): string {
  return `${number.format(km)} km`;
}

const days = (value: number) => `${number.format(value)} ${value === 1 ? 'day' : 'days'}`;

/** AC2: a vehicle whose most critical rule is DUE or DUE_SOON is highlighted. */
export function needsAttention(vehicle: Vehicle): boolean {
  return vehicle.maintenance.overallStatus !== 'OK';
}

/** Second line of the maintenance bar, e.g. "Oil change · 100 km left · 140 days left". */
export function maintenanceDetail(m: MaintenanceSummary): string {
  if (!m.nextRuleCode) return 'No rule due soon';
  const parts = [label(m.nextRuleCode)];
  if (m.remainingKm != null) {
    parts.push(m.remainingKm < 0 ? `${formatKm(-m.remainingKm)} overdue` : `${formatKm(m.remainingKm)} left`);
  }
  if (m.remainingDays != null) {
    parts.push(m.remainingDays < 0 ? `${days(-m.remainingDays)} overdue` : `${days(m.remainingDays)} left`);
  }
  return parts.join(' · ');
}

/** "Minibus · 9 seats · Diesel" */
export function vehicleSummary(vehicle: Vehicle): string {
  return [label(vehicle.type), `${vehicle.seatCount} seats`, label(vehicle.fuelType)].join(' · ');
}
