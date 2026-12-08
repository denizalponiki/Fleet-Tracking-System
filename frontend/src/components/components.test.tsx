import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { Banner } from './Banner';
import { Button } from './Button';
import { Chip } from './Chip';
import { statusTone } from './status';
import { Input } from './Input';

describe('Chip', () => {
  it('writes the status as text', () => {
    render(<Chip tone="warning">DUE_SOON</Chip>);
    expect(screen.getByText('DUE_SOON')).toBeInTheDocument();
  });

  it('maps API status values to tones', () => {
    expect(statusTone('AVAILABLE')).toBe('success');
    expect(statusTone('IN_MAINTENANCE')).toBe('warning');
    expect(statusTone('DUE')).toBe('danger');
    expect(statusTone('CONFIRMED')).toBe('info');
    expect(statusTone('SOMETHING_NEW')).toBe('neutral');
  });
});

describe('Button', () => {
  it('is disabled while loading so a form cannot be sent twice', async () => {
    const onClick = vi.fn();
    render(
      <Button loading onClick={onClick}>
        Save
      </Button>,
    );
    const button = screen.getByRole('button');
    expect(button).toBeDisabled();
    await userEvent.click(button);
    expect(onClick).not.toHaveBeenCalled();
  });
});

describe('Input', () => {
  it('links the label and shows the error next to the field', () => {
    render(<Input label="Odometer (km)" error="Must be ≥ pickup odometer (59,450)" />);
    const input = screen.getByLabelText('Odometer (km)');
    expect(input).toHaveAttribute('aria-invalid', 'true');
    expect(input).toHaveAccessibleDescription('Must be ≥ pickup odometer (59,450)');
  });
});

describe('Banner', () => {
  it('announces errors as alerts', () => {
    render(
      <Banner tone="danger" title="Checklist incomplete">
        Required items not checked: TIRES, LIGHTS.
      </Banner>,
    );
    expect(screen.getByRole('alert')).toHaveTextContent('Checklist incomplete');
  });
});
