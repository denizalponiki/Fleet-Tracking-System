import type { Schemas } from '../api/client';

export type HandoverMode = 'pickup' | 'return';
export type ChecklistTemplate = Schemas['ChecklistTemplate'];
export type ChecklistTemplateItem = ChecklistTemplate['items'][number];
export type HandoverRecord = Schemas['HandoverRecord'];
export type ReturnResult = Schemas['ReturnResult'];
export type Reservation = Schemas['Reservation'];
export type NewDamage = Schemas['NewDamage'];
export type DamageReport = Schemas['DamageReport'];
export type DamageArea = NewDamage['area'];
export type DamageSeverity = NewDamage['severity'];

/** Which reservations each checklist is for, and which template it uses (docs/openapi.yaml). */
export const MODE = {
  pickup: { status: 'CONFIRMED', template: 'PICKUP' },
  return: { status: 'ACTIVE', template: 'RETURN' },
} as const;

export const DAMAGE_AREAS: DamageArea[] = ['FRONT', 'REAR', 'LEFT', 'RIGHT', 'ROOF', 'INTERIOR', 'WINDSHIELD', 'TIRES', 'OTHER'];
export const DAMAGE_SEVERITIES: DamageSeverity[] = ['MINOR', 'MODERATE', 'SEVERE'];

export type DamageForm = { area: DamageArea | ''; severity: DamageSeverity | ''; description: string };
export const EMPTY_DAMAGE: DamageForm = { area: '', severity: '', description: '' };

export type HandoverForm = {
  odometerKm: string;
  fuelLevelPercent: string;
  /** Ticked item codes. */
  checked: string[];
  damages: DamageForm[];
};

export type DamageErrors = Partial<Record<keyof DamageForm, string>>;
export type HandoverErrors = {
  odometerKm?: string;
  fuelLevelPercent?: string;
  items?: string;
  damages?: DamageErrors[];
};

function wholeNumber(text: string): number | null {
  return /^\d+$/.test(text.trim()) ? Number(text) : null;
}

const number = new Intl.NumberFormat('en-US');
export const km = (value: number) => `${number.format(value)} km`;

/** The limits of `NewDamage`. */
export function validateDamage(damage: DamageForm): DamageErrors {
  const errors: DamageErrors = {};
  if (!damage.area) errors.area = 'Choose an area.';
  if (!damage.severity) errors.severity = 'Choose a severity.';
  const length = damage.description.trim().length;
  if (length < 3 || length > 500) errors.description = 'Describe the damage in 3–500 characters.';
  return errors;
}

/** US-26: the server refuses a pickup earlier than this with 409 INVALID_RESERVATION_STATE. */
export const PICKUP_OPENS_HOURS = 2;

export function pickupOpensAt(startAt: string): Date {
  return new Date(new Date(startAt).getTime() - PICKUP_OPENS_HOURS * 60 * 60 * 1000);
}

/**
 * The same rules the server applies (PickupRequest / ReturnRequest, 422 ODOMETER_DECREASED and
 * CHECKLIST_INCOMPLETE). `minOdometer` is the vehicle's mileage for a pickup and the pickup mileage
 * for a return; the server checks again.
 */
export function validateHandover(form: HandoverForm, items: ChecklistTemplateItem[], minOdometer: number | null): HandoverErrors {
  const errors: HandoverErrors = {};
  const odometer = wholeNumber(form.odometerKm);
  if (odometer === null) errors.odometerKm = 'Enter the odometer reading in km.';
  else if (minOdometer !== null && odometer < minOdometer) errors.odometerKm = `The odometer cannot be lower than ${km(minOdometer)}.`;

  const fuel = wholeNumber(form.fuelLevelPercent);
  if (fuel === null || fuel > 100) errors.fuelLevelPercent = 'Enter a fuel level between 0 and 100.';

  const missing = items.filter((item) => item.required && !form.checked.includes(item.code)).map((item) => item.label);
  if (missing.length > 0) errors.items = `Tick every required item: ${missing.join(', ')}.`;

  const damageErrors = form.damages.map(validateDamage);
  if (damageErrors.some((e) => Object.keys(e).length > 0)) errors.damages = damageErrors;
  return errors;
}

export function hasErrors(errors: HandoverErrors): boolean {
  return Object.keys(errors).length > 0;
}

/** "570 km is more than the estimate × 1.3 (400 × 1.3 = 520 km)." */
export function kmLimitText(tripKm: number, estimatedKm: number): string {
  return `${km(tripKm)} is more than the estimate × 1.3 (${number.format(estimatedKm)} × 1.3 = ${km(Math.round(estimatedKm * 1.3))}).`;
}
