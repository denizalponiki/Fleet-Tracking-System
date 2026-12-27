export type ChipTone = 'success' | 'info' | 'warning' | 'danger' | 'neutral';

const TONES: Record<ChipTone, string> = {
  success: 'bg-green-600',
  info: 'bg-primary',
  warning: 'bg-amber-600',
  danger: 'bg-red-600',
  neutral: 'bg-slate-500',
};

/** A status: its name in plain text after a coloured line. The name is always written, never shown by colour alone (NFR-ACC-02). */
export function Chip({ tone = 'neutral', children }: { tone?: ChipTone; children: string }) {
  return (
    <span className="inline-flex items-center gap-2 whitespace-nowrap text-sm font-medium text-slate-800">
      <span aria-hidden="true" className={`h-4 w-1 shrink-0 ${TONES[tone]}`} />
      {children}
    </span>
  );
}
