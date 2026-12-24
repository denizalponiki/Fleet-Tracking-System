/** Codes that do not read well when they are only put in sentence case. */
const SPECIAL: Record<string, string> = {
  OK: 'OK',
  SUV: 'SUV',
  TIRES: 'Tyres',
  TIRE_LIFE: 'Tyre life',
};

/** Text for an enum value of docs/openapi.yaml: DUE_SOON becomes "Due soon". The API itself always gets the code. */
export function label(code: string): string {
  const words = code.replaceAll('_', ' ').toLowerCase();
  return SPECIAL[code] ?? words.charAt(0).toUpperCase() + words.slice(1);
}

/** Status values that the server also writes inside its sentences, e.g. "06 FS 101 is IN_MAINTENANCE.". */
const IN_SENTENCES = /\b(AVAILABLE|IN_USE|IN_MAINTENANCE|OUT_OF_SERVICE|CONFIRMED|ACTIVE|COMPLETED|CANCELLED|DUE_SOON|DUE)\b/g;

/** A sentence of the server with those values in plain words. Plates and other capitals stay as they are. */
export function plainText(sentence: string): string {
  return sentence.replace(IN_SENTENCES, (code) => label(code).toLowerCase());
}
