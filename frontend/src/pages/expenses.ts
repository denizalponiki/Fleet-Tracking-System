import type { Schemas } from '../api/client';

export type Expense = Schemas['Expense'];
export type ExpenseCategory = Schemas['ExpenseCategory'];

export const EXPENSE_CATEGORIES: ExpenseCategory[] = ['TOLL', 'BRIDGE', 'PARKING', 'CAR_WASH', 'OTHER'];

export type ExpenseForm = {
  vehicleId: string;
  category: ExpenseCategory | '';
  amount: string;
  spentAt: string; // datetime-local
  description: string;
};
export type ExpenseErrors = Partial<Record<keyof ExpenseForm, string>>;

const YEAR_MS = 365 * 24 * 60 * 60 * 1000;
/** Tolls, parking and car washes stay far below this, so a higher amount probably has a digit too many. */
const HIGH_AMOUNT_TRY = 10_000;

/** The limits of `NewExpense` in docs/openapi.yaml, plus dates that cannot be right. */
export function validateExpense(form: ExpenseForm, now: string): ExpenseErrors {
  const errors: ExpenseErrors = {};
  if (!form.vehicleId) errors.vehicleId = 'Choose the vehicle.';
  if (!form.category) errors.category = 'Choose what the money was spent on.';
  if (!(Number(form.amount) > 0)) errors.amount = 'Enter the amount, more than 0.';
  if (!form.spentAt) errors.spentAt = 'Enter the date and time of the payment.';
  else if (form.spentAt > now) errors.spentAt = 'The payment cannot be in the future.';
  else if (new Date(now).getTime() - new Date(form.spentAt).getTime() > YEAR_MS) errors.spentAt = 'This is more than a year ago. Check the date.';
  if (form.description.length > 300) errors.description = 'At most 300 characters.';
  return errors;
}

/** `null` when the amount is believable for a trip expense. */
export function amountDoubt(amount: string): string | null {
  return Number(amount) > HIGH_AMOUNT_TRY ? 'This is a high amount for a trip expense.' : null;
}

/** Newest first; the contract does not promise an order. */
export function newestFirst(expenses: Expense[]): Expense[] {
  return [...expenses].sort((a, b) => new Date(b.spentAt).getTime() - new Date(a.spentAt).getTime());
}
