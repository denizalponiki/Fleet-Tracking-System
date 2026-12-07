import { useId, type InputHTMLAttributes } from 'react';

type Props = InputHTMLAttributes<HTMLInputElement> & { label: string; helper?: string; error?: string };

/** Figma component "Input": visible label, helper text, and the error shown next to the field. */
export function Input({ label, helper, error, className = '', ...rest }: Props) {
  const id = useId();
  const hintId = `${id}-hint`;
  return (
    <div className={`flex flex-col gap-2 ${className}`}>
      <label htmlFor={id} className="text-[13px] font-semibold text-navy">
        {label}
      </label>
      <input
        id={id}
        aria-invalid={error ? true : undefined}
        aria-describedby={error || helper ? hintId : undefined}
        className={`rounded-[10px] border bg-field px-3 py-3 text-sm outline-none focus:ring-2 ${
          error ? 'border-red-600 focus:border-red-600 focus:ring-red-100' : 'border-line focus:border-primary focus:ring-tint-200'
        }`}
        {...rest}
      />
      {(error || helper) && (
        <p id={hintId} className={`text-xs ${error ? 'text-red-600' : 'text-slate-500'}`}>
          {error ?? helper}
        </p>
      )}
    </div>
  );
}
