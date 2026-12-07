export type ChipTone = 'success' | 'info' | 'warning' | 'danger' | 'neutral';

const TONES: Record<ChipTone, string> = {
  success: 'bg-green-100 text-green-800',
  info: 'bg-tint-100 text-navy',
  warning: 'bg-amber-100 text-amber-800',
  danger: 'bg-red-100 text-red-800',
  neutral: 'bg-slate-100 text-slate-700',
};

/** Figma component "Chip". Status is always written as text, never shown by colour alone (NFR-ACC-02). */
export function Chip({ tone = 'neutral', children }: { tone?: ChipTone; children: string }) {
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-semibold ${TONES[tone]}`}>
      <span aria-hidden="true" className="h-1.5 w-1.5 rounded-full bg-current" />
      {children}
    </span>
  );
}

/** Tone for the status values defined in docs/openapi.yaml. */
export function statusTone(status: string): ChipTone {
  switch (status) {
    case 'AVAILABLE':
    case 'OK':
    case 'COMPLETED':
      return 'success';
    case 'IN_USE':
    case 'CONFIRMED':
    case 'ACTIVE':
      return 'info';
    case 'IN_MAINTENANCE':
    case 'DUE_SOON':
      return 'warning';
    case 'DUE':
    case 'OVERDUE':
    case 'OPEN':
    case 'BLOCKED':
      return 'danger';
    default:
      return 'neutral';
  }
}
