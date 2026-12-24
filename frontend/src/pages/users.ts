import type { Schemas } from '../api/client';
import { today } from './maintenance';

export type User = Schemas['User'];
export type Role = Schemas['Role'];
export type License = Schemas['License'];
export type LicenseClass = Schemas['LicenseClass'];

export const ROLES: Role[] = ['STAFF', 'FLEET_MANAGER', 'MAINTENANCE_OFFICER'];
export const LICENSE_CLASSES: LicenseClass[] = ['B', 'BE', 'C1', 'C', 'D1', 'D'];

export type UserForm = { fullName: string; email: string; role: Role; department: string; password: string };
export type LicenseForm = { licenseClass: LicenseClass | ''; licenseNumber: string; issuedAt: string; expiresAt: string };
type Errors<T> = Partial<Record<keyof T, string>>;

export const EMPTY_USER: UserForm = { fullName: '', email: '', role: 'STAFF', department: '', password: '' };
export const EMPTY_LICENSE: LicenseForm = { licenseClass: '', licenseNumber: '', issuedAt: '', expiresAt: '' };

/** The limit of NewUser and ResetPasswordRequest; the server refuses a password of only spaces. */
export function passwordError(password: string): string | undefined {
  return password.trim().length < 8 ? 'The password needs at least 8 characters.' : undefined;
}

/** The limits of NewUser in docs/openapi.yaml. */
export function validateUser(form: UserForm): Errors<UserForm> {
  const errors: Errors<UserForm> = {};
  const name = form.fullName.trim();
  if (name.length < 2 || name.length > 100) errors.fullName = 'Enter the full name in 2–100 characters.';
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(form.email.trim())) errors.email = 'Enter a valid email address.';
  const password = passwordError(form.password);
  if (password) errors.password = password;
  return errors;
}

/** The limits of NewLicense; the server checks the dates again. */
export function validateLicense(form: LicenseForm, now = today()): Errors<LicenseForm> {
  const errors: Errors<LicenseForm> = {};
  const number = form.licenseNumber.trim();
  if (!form.licenseClass) errors.licenseClass = 'Choose the class.';
  if (number.length < 3 || number.length > 20) errors.licenseNumber = 'Enter the licence number in 3–20 characters.';
  else if (!/^[A-Za-zÇĞİÖŞÜçğıöşü0-9 -]+$/.test(number) || !/[^ -]/.test(number)) errors.licenseNumber = 'Use only letters, digits, spaces and hyphens.';
  if (!form.issuedAt) errors.issuedAt = 'Enter the issue date.';
  else if (form.issuedAt < '1950-01-01') errors.issuedAt = 'Check the year of the issue date.';
  else if (form.issuedAt > now) errors.issuedAt = 'The issue date cannot be in the future.';
  if (!form.expiresAt) errors.expiresAt = 'Enter the expiry date.';
  else if (form.expiresAt < now) errors.expiresAt = 'This licence has already expired.';
  else if (form.expiresAt > '2100-01-01') errors.expiresAt = 'Check the year of the expiry date.';
  else if (form.issuedAt && form.expiresAt <= form.issuedAt) errors.expiresAt = 'The expiry date must be after the issue date.';
  return errors;
}

export function isExpired(license: License, now = today()): boolean {
  return license.expiresAt < now;
}
