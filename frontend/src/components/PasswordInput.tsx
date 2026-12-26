import { useState, type ComponentProps } from 'react';
import { Icon } from './Icon';
import { Input } from './Input';

/** Password field with the usual eye button to check what was typed. */
export function PasswordInput(props: Omit<ComponentProps<typeof Input>, 'type' | 'action'>) {
  const [shown, setShown] = useState(false);
  const action = shown ? 'Hide password' : 'Show password';
  return (
    <Input
      {...props}
      type={shown ? 'text' : 'password'}
      action={
        <button
          type="button"
          aria-label={action}
          title={action}
          onClick={() => setShown(!shown)}
          className="flex h-full w-11 items-center justify-center rounded-[10px] text-slate-500 hover:text-primary"
        >
          <Icon name={shown ? 'eye' : 'eye-off'} />
        </button>
      }
    />
  );
}
