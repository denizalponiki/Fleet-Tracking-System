import type { ChangeEvent, FormEvent, InputHTMLAttributes } from 'react';
import { Input } from './Input';

type Props = Omit<InputHTMLAttributes<HTMLInputElement>, 'type' | 'inputMode' | 'value'> & {
  label: string;
  helper?: string;
  error?: string;
  value: string;
  onChange: (event: ChangeEvent<HTMLInputElement>) => void;
  /** Digits before the decimal separator. */
  maxDigits?: number;
  /** Digits after the separator; 0 allows whole numbers only. */
  decimals?: number;
};

/**
 * A field that takes digits only. `type="number"` is not enough: browsers accept e, +, - and . in it
 * ("1e5" is a number for them) and change the value with the mouse wheel. A comma is taken as the decimal point.
 */
export function NumberInput({ value, onChange, maxDigits = 7, decimals = 0, ...rest }: Props) {
  const allowed = new RegExp(`^\\d{0,${maxDigits}}${decimals > 0 ? `([.,]\\d{0,${decimals}})?` : ''}$`);

  // Stopping the key here keeps the caret in place.
  function check(event: FormEvent<HTMLInputElement>) {
    const typed = (event.nativeEvent as InputEvent).data;
    if (typed == null) return;
    const { value: text, selectionStart, selectionEnd } = event.currentTarget;
    const next = text.slice(0, selectionStart ?? text.length) + typed + text.slice(selectionEnd ?? text.length);
    if (!allowed.test(next)) event.preventDefault();
  }

  // Pasted and dropped text arrives here: it is taken whole or not at all, so "-5" never turns into 5.
  function change(event: ChangeEvent<HTMLInputElement>) {
    const text = event.target.value.trim();
    if (!allowed.test(text)) return;
    event.target.value = text.replace(',', '.');
    onChange(event);
  }

  return <Input {...rest} type="text" inputMode={decimals > 0 ? 'decimal' : 'numeric'} autoComplete="off" value={value} onBeforeInput={check} onChange={change} />;
}
