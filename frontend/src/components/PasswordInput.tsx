import { useState, type ComponentProps } from 'react';
import { Input } from './Input';

/** Password field with the usual button to check what was typed. */
export function PasswordInput(props: Omit<ComponentProps<typeof Input>, 'type' | 'action'>) {
  const [shown, setShown] = useState(false);
  return (
    <Input
      {...props}
      type={shown ? 'text' : 'password'}
      action={
        <button type="button" aria-pressed={shown} aria-label="Show password" onClick={() => setShown(!shown)} className="px-3 text-[13px] font-semibold text-primary hover:underline">
          {shown ? 'Hide' : 'Show'}
        </button>
      }
    />
  );
}
