import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { ROUTER_FUTURE } from '../App';
import { sentence } from '../test/sentence';
import { validateExpense, type Expense, type ExpenseForm } from './expenses';
import { ExpensesPage } from './ExpensesPage';

const VEHICLE = { id: 'v102', plate: '06 FS 102', type: 'MINIBUS', odometerKm: 59450, status: 'AVAILABLE' };
const ELIF = { id: 'u1', fullName: 'Elif Demir' };
const TOLL: Expense = { id: 'e1', vehicleId: 'v102', category: 'TOLL', amount: 120.5, spentAt: '2026-11-08T09:00:00+03:00', recordedBy: ELIF };
const WASH: Expense = { id: 'e2', vehicleId: 'v102', category: 'CAR_WASH', amount: 300, spentAt: '2026-11-09T18:00:00+03:00', description: 'After the Konya trip', recordedBy: ELIF };

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': status >= 400 ? 'application/problem+json' : 'application/json' } });
}

function open({ list = [], post = () => json(TOLL, 201) }: { list?: Expense[]; post?: () => Response } = {}) {
  const bodies: unknown[] = [];
  const lists: string[] = [];
  vi.stubGlobal('fetch', async (request: Request) => {
    const url = new URL(request.url);
    if (url.pathname.endsWith('/vehicles')) return json({ content: [VEHICLE], page: { page: 0, size: 100, totalElements: 1, totalPages: 1 } });
    if (!url.pathname.endsWith('/expenses')) throw new Error(`Unexpected call ${request.method} ${url.pathname}`);
    if (request.method === 'GET') {
      lists.push(url.search);
      return json(list);
    }
    bodies.push(await request.json());
    return post();
  });
  render(
    <MemoryRouter future={ROUTER_FUTURE}>
      <ExpensesPage />
    </MemoryRouter>,
  );
  return { user: userEvent.setup(), bodies, lists };
}

async function fill(user: ReturnType<typeof userEvent.setup>, amount = '120,5') {
  await screen.findByRole('option', { name: '06 FS 102 · Minibus' });
  await user.selectOptions(screen.getByLabelText('Vehicle'), 'v102');
  await user.selectOptions(screen.getByLabelText('Category'), 'Toll');
  await user.type(screen.getByLabelText('Amount (TRY)'), amount);
}

beforeEach(() => vi.useFakeTimers({ toFake: ['Date'], now: new Date('2026-11-10T09:00:00+03:00') }));
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe('ExpensesPage (US-32)', () => {
  it('AC1: saves an expense, keeps the vehicle and loads the list again', async () => {
    const { user, bodies, lists } = open();
    await fill(user);
    await user.type(screen.getByLabelText('Description (optional)'), ' Osmangazi bridge ');
    await user.click(screen.getByRole('button', { name: 'Save expense' }));

    expect(await screen.findByText(sentence('06 FS 102: toll, 120.50 TRY.'))).toBeInTheDocument();
    expect(bodies).toEqual([{ vehicleId: 'v102', category: 'TOLL', amount: 120.5, spentAt: '2026-11-10T09:00:00+03:00', description: 'Osmangazi bridge' }]);
    expect(screen.getByLabelText('Vehicle')).toHaveValue('v102');
    expect(screen.getByLabelText('Amount (TRY)')).toHaveValue('');
    expect(lists).toEqual(['?vehicleId=v102', '?vehicleId=v102']);
  });

  it('AC2: an amount of 0 is refused next to the field and nothing is sent', async () => {
    const { user, bodies } = open();
    await fill(user, '0');
    await user.click(screen.getByRole('button', { name: 'Save expense' }));
    expect(screen.getByText('Enter the amount, more than 0.')).toBeInTheDocument();
    expect(bodies).toEqual([]);
  });

  it('lists the expenses of the vehicle, newest first, with the total', async () => {
    const { user } = open({ list: [TOLL, WASH] });
    expect(await screen.findByText('Choose a vehicle to see its expenses.')).toBeInTheDocument();
    await fill(user);
    const rows = await screen.findAllByTestId('expense');
    expect(within(rows[0]!).getByText('Car wash')).toBeInTheDocument();
    expect(within(rows[0]!).getByText('After the Konya trip')).toBeInTheDocument();
    expect(within(rows[1]!).getByText('Toll')).toBeInTheDocument();
    expect(screen.getByRole('row', { name: 'Total 420.50 TRY' })).toBeInTheDocument();
  });

  it('asks once about a very high amount', async () => {
    const { user, bodies } = open();
    await fill(user, '120500');
    await user.click(screen.getByRole('button', { name: 'Save expense' }));
    expect(screen.getByText('Is this number right?')).toBeInTheDocument();
    expect(bodies).toHaveLength(0);
    await user.click(screen.getByRole('button', { name: 'Save expense' }));
    expect(await screen.findByText('Expense saved')).toBeInTheDocument();
    expect(bodies).toHaveLength(1);
  });

  it('shows the errors of the server and keeps the form', async () => {
    const problem = { title: 'Validation error', status: 400, code: 'VALIDATION_ERROR', detail: '1 field is invalid.', errors: [{ field: 'spentAt', message: 'spentAt must not be in the future.' }] };
    const { user } = open({ post: () => json(problem, 400) });
    await fill(user);
    await user.click(screen.getByRole('button', { name: 'Save expense' }));
    expect(await screen.findByText('spentAt must not be in the future.')).toBeInTheDocument();
    expect(screen.getByLabelText('Amount (TRY)')).toHaveValue('120.5');
  });
});

describe('validateExpense', () => {
  const now = '2026-11-10T09:00';
  const form: ExpenseForm = { vehicleId: 'v102', category: 'PARKING', amount: '80', spentAt: '2026-11-09T12:00', description: '' };

  it('accepts a normal expense and names what is missing', () => {
    expect(validateExpense(form, now)).toEqual({});
    expect(Object.keys(validateExpense({ vehicleId: '', category: '', amount: '', spentAt: '', description: '' }, now))).toEqual(['vehicleId', 'category', 'amount', 'spentAt']);
  });

  it('refuses dates and texts that cannot be right', () => {
    expect(validateExpense({ ...form, spentAt: '2026-11-11T09:00' }, now).spentAt).toMatch(/future/);
    expect(validateExpense({ ...form, spentAt: '1900-01-01T09:00' }, now).spentAt).toMatch(/more than a year ago/);
    expect(validateExpense({ ...form, description: 'x'.repeat(301) }, now).description).toBe('At most 300 characters.');
  });
});
