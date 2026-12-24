import type { ReactNode } from 'react';
import { PlateText } from './Plate';

type Tone = 'info' | 'success' | 'warning' | 'danger';

const TONES: Record<Tone, string> = {
  info: 'border-primary bg-[#EEF9FC] text-navy',
  success: 'border-green-600 bg-green-50 text-green-800',
  warning: 'border-amber-600 bg-amber-50 text-amber-800',
  danger: 'border-red-600 bg-red-50 text-red-800',
};

/** Figma component "Banner". Errors use role="alert" so screen readers announce them. */
export function Banner({ tone = 'info', title, children }: { tone?: Tone; title: string; children?: ReactNode }) {
  return (
    <div role={tone === 'danger' ? 'alert' : 'status'} className={`rounded-xl border-l-4 px-5 py-3 ${TONES[tone]}`}>
      <p className="text-sm font-semibold">
        <PlateText>{title}</PlateText>
      </p>
      {children && <div className="mt-1 text-[13px]">
          <PlateText>{children}</PlateText>
        </div>}
    </div>
  );
}
