import { useId, type InputHTMLAttributes, type ReactNode } from 'react';

type Props = InputHTMLAttributes<HTMLInputElement> & { label: string; helper?: string; error?: string; action?: ReactNode };

/** Without a maximum, browsers let the user type a year with six digits. */
const LATEST: Partial<Record<string, string>> = { date: '9999-12-31', 'datetime-local': '9999-12-31T23:59' };

/** Figma component "Input": visible label, helper text, and the error shown next to the field. */
export function Input({ label, helper, error, action, className = '', ...rest }: Props) {
  const id = useId();
  const hintId = `${id}-hint`;
  return (
    <div className={`flex flex-col gap-2 ${className}`}>
      <label htmlFor={id} className="text-[13px] font-semibold text-navy">
        {label}
      </label>
      <div className="relative flex">
        <input
        id={id}
        max={rest.type ? LATEST[rest.type] : undefined}
        aria-invalid={error ? true : undefined}
        aria-describedby={error || helper ? hintId : undefined}
        className={`w-full min-w-0 rounded-[10px] border bg-field py-3 pl-3 text-sm ${action ? 'pr-16' : 'pr-3'} outline-none focus:ring-2 ${
          error ? 'border-red-600 focus:border-red-600 focus:ring-red-100' : 'border-line focus:border-primary focus:ring-tint-200'
        }`}
        {...rest}
      />
        {action && <span className="absolute inset-y-0 right-0 flex items-center">{action}</span>}
      </div>
      {(error || helper) && (
        <p id={hintId} className={`text-xs ${error ? 'text-red-600' : 'text-slate-500'}`}>
          {error ?? helper}
        </p>
      )}
    </div>
  );
}
