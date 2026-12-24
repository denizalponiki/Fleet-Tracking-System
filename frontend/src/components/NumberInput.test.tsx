import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { useState } from 'react';
import { NumberInput } from './NumberInput';

function Field(props: { decimals?: number; maxDigits?: number; start?: string }) {
  const [value, setValue] = useState(props.start ?? '');
  return <NumberInput label="Amount" value={value} onChange={(e) => setValue(e.target.value)} decimals={props.decimals} maxDigits={props.maxDigits} />;
}

const field = () => screen.getByLabelText('Amount');

describe('NumberInput', () => {
  it('ignores letters and signs, also the e that number fields accept', async () => {
    render(<Field />);
    await userEvent.type(field(), '1e2+3-4.5,6 x');
    expect(field()).toHaveValue('123456');
  });

  it('takes one decimal separator and turns a comma into a point', async () => {
    render(<Field decimals={2} />);
    await userEvent.type(field(), '48,5e.67');
    expect(field()).toHaveValue('48.56');
  });

  it('stops at the longest allowed number', async () => {
    render(<Field maxDigits={3} />);
    await userEvent.type(field(), '1000');
    expect(field()).toHaveValue('100');
  });

  it('takes pasted text whole or not at all', async () => {
    render(<Field start="7" />);
    await userEvent.clear(field());
    await userEvent.click(field());
    await userEvent.paste('-5');
    expect(field()).toHaveValue('');
    await userEvent.paste('1e5');
    expect(field()).toHaveValue('');
    await userEvent.paste('59880');
    expect(field()).toHaveValue('59880');
  });
});
