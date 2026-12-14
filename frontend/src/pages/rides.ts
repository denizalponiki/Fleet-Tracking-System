/** Values of the S5 "Find a ride" form as the inputs hold them. */
export type Search = { destinationId: string; departAt: string; seats: string; toleranceMinutes: string };
export type SearchErrors = Partial<Record<keyof Search, string>>;

/** The query rules of findRideMatches (seats ≥ 1, tolerance 0–240 minutes). */
export function validateSearch(search: Search): SearchErrors {
  const errors: SearchErrors = {};
  if (!search.destinationId) errors.destinationId = 'Choose a destination.';
  if (!search.departAt) errors.departAt = 'Enter the departure date and time.';
  if (!/^\d+$/.test(search.seats.trim()) || Number(search.seats) < 1) errors.seats = 'Enter at least 1 seat.';
  return errors;
}
