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

type VehicleUpdate = Schemas['VehicleUpdate'];

export type VehicleForm = { brandModel: string; modelYear: string; seatCount: string; tankCapacityLiters: string; requiredLicenseClass: Vehicle['requiredLicenseClass'] };
export type VehicleErrors = Partial<Record<keyof VehicleForm, string>>;

export function vehicleForm(vehicle: Vehicle): VehicleForm {
  return {
    brandModel: vehicle.brandModel ?? '',
    modelYear: vehicle.modelYear == null ? '' : String(vehicle.modelYear),
    seatCount: String(vehicle.seatCount),
    tankCapacityLiters: String(vehicle.tankCapacityLiters),
    requiredLicenseClass: vehicle.requiredLicenseClass,
  };
}

const between = (text: string, min: number, max: number) => text !== '' && Number(text) >= min && Number(text) <= max;

/** The limits of `VehicleUpdate`. The model year may stay empty only when the vehicle has none yet. */
export function validateVehicle(form: VehicleForm, vehicle: Vehicle): VehicleErrors {
  const errors: VehicleErrors = {};
  if (form.brandModel.length > 80) errors.brandModel = 'At most 80 characters.';
  if (!(form.modelYear === '' && vehicle.modelYear == null) && !between(form.modelYear, 1990, 2030)) errors.modelYear = 'Enter a year between 1990 and 2030.';
  if (!between(form.seatCount, 1, 60)) errors.seatCount = 'Enter a number between 1 and 60.';
  if (!between(form.tankCapacityLiters, 0.01, 300)) errors.tankCapacityLiters = 'Enter the litres, more than 0 and at most 300.';
  return errors;
}

/** Only what changed, so an edit never writes back an old value of another field. */
export function vehicleChanges(form: VehicleForm, vehicle: Vehicle): VehicleUpdate {
  const changes: VehicleUpdate = {};
  if (form.brandModel.trim() !== (vehicle.brandModel ?? '')) changes.brandModel = form.brandModel.trim();
  if (form.modelYear !== '' && Number(form.modelYear) !== vehicle.modelYear) changes.modelYear = Number(form.modelYear);
  if (Number(form.seatCount) !== vehicle.seatCount) changes.seatCount = Number(form.seatCount);
  if (Number(form.tankCapacityLiters) !== vehicle.tankCapacityLiters) changes.tankCapacityLiters = Number(form.tankCapacityLiters);
  if (form.requiredLicenseClass !== vehicle.requiredLicenseClass) changes.requiredLicenseClass = form.requiredLicenseClass;
  return changes;
}

/** The changes a person may make (POST /vehicles/{vehicleId}/status); checklists and service records do the rest. */
export const MANUAL_STATUS: Record<VehicleStatus, VehicleStatus[]> = {
  AVAILABLE: ['OUT_OF_SERVICE', 'IN_MAINTENANCE'],
  OUT_OF_SERVICE: ['IN_MAINTENANCE'],
  IN_USE: [],
  IN_MAINTENANCE: [],
};

/** What brings a vehicle out of a status, shown next to the status. */
export const STATUS_HELP: Record<VehicleStatus, string | null> = {
  AVAILABLE: null,
  OUT_OF_SERVICE: 'To bring it back, change the status to “In maintenance”. Recording the service then makes it available.',
  IN_USE: 'The status changes when the driver completes the return checklist.',
  IN_MAINTENANCE: 'It becomes available again when the maintenance officer records the service.',
};
