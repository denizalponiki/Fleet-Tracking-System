import type { ButtonHTMLAttributes } from 'react';

type Variant = 'primary' | 'secondary' | 'danger';

const STYLES: Record<Variant, string> = {
  primary: 'bg-primary text-white hover:bg-primary-dark',
  secondary: 'border border-tint-300 bg-white text-navy hover:bg-tint-100',
  danger: 'bg-red-600 text-white hover:bg-red-700',
};

type Props = ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; loading?: boolean };

/** Figma component "Button". While `loading`, the button is disabled to prevent double submits (§5). */
export function Button({ variant = 'primary', loading = false, disabled, className = '', children, ...rest }: Props) {
  return (
    <button
      type="button"
      {...rest}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      className={`inline-flex items-center justify-center rounded-[10px] px-[18px] py-3 text-sm font-semibold transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent disabled:cursor-not-allowed disabled:bg-slate-200 disabled:text-slate-400 disabled:border-transparent ${STYLES[variant]} ${className}`}
    >
      {loading ? 'Please wait…' : children}
    </button>
  );
}
