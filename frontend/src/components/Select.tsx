import { useId, type SelectHTMLAttributes } from 'react';

type Props = SelectHTMLAttributes<HTMLSelectElement> & { label: string; helper?: string; error?: string };

/** Same look and error handling as Input, for a fixed list of choices. */
export function Select({ label, helper, error, className = '', children, ...rest }: Props) {
  const id = useId();
  const hintId = `${id}-hint`;
  return (
    <div className={`flex flex-col gap-2 ${className}`}>
      <label htmlFor={id} className="text-[13px] font-semibold text-navy">
        {label}
      </label>
      <select
        id={id}
        aria-invalid={error ? true : undefined}
        aria-describedby={error || helper ? hintId : undefined}
        className={`rounded-[10px] border bg-field px-3 py-3 text-sm outline-none focus:ring-2 ${
          error ? 'border-red-600 focus:border-red-600 focus:ring-red-100' : 'border-line focus:border-primary focus:ring-tint-200'
        }`}
        {...rest}
      >
        {children}
      </select>
      {(error || helper) && (
        <p id={hintId} className={`text-xs ${error ? 'text-red-600' : 'text-slate-500'}`}>
          {error ?? helper}
        </p>
      )}
    </div>
  );
}
