import { render, screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { ROUTER_FUTURE } from '../App';
import { isExpired, validateLicense, validateUser } from './users';
import { UsersPage } from './UsersPage';

const ELIF = { id: 'u1', email: 'elif.demir@campus.edu.tr', fullName: 'Elif Demir', role: 'STAFF', department: 'Computer Engineering' };
const MANAGER = { id: 'u2', email: 'manager@campus.edu.tr', fullName: 'Fleet Manager', role: 'FLEET_MANAGER' };
const D1 = { id: 'l1', licenseClass: 'D1', licenseNumber: '123456', issuedAt: '2024-05-14', expiresAt: '2099-05-14', verified: false };
const OLD = { id: 'l0', licenseClass: 'B', licenseNumber: '100000', issuedAt: '2010-01-01', expiresAt: '2020-01-01', verified: true };
const PROFILE = { userId: 'u1', fullName: 'Elif Demir', employeeNo: 'P-10423', canDrive: false, licenses: [D1, OLD] };

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': status >= 400 ? 'application/problem+json' : 'application/json' } });
}

type Handler = (request: Request) => Response | Promise<Response>;
function stub(routes: Record<string, Handler> = {}) {
  const all: Record<string, Handler> = {
    'GET /users': () => json({ content: [ELIF, MANAGER], page: { page: 0, size: 100, totalElements: 2, totalPages: 1 } }),
    'GET /drivers/u1': () => json(PROFILE),
    ...routes,
  };
  const fetchMock = vi.fn(async (request: Request) => all[`${request.method} ${new URL(request.url).pathname.replace('/api/v1', '')}`]!(request));
  vi.stubGlobal('fetch', fetchMock);
  return fetchMock;
}

function renderPage(search = '') {
  render(
    <MemoryRouter initialEntries={[`/users${search}`]} future={ROUTER_FUTURE}>
      <UsersPage />
    </MemoryRouter>,
  );
  return userEvent.setup();
}

afterEach(() => vi.unstubAllGlobals());

describe('UsersPage', () => {
  it('lists the users with readable roles and filters by role', async () => {
    stub();
    const user = renderPage();
    const rows = await screen.findAllByTestId('user-row');
    expect(rows).toHaveLength(2);
    expect(rows[0]).toHaveTextContent('Elif Demirelif.demir@campus.edu.trStaffComputer Engineering');
    await user.click(screen.getByRole('button', { name: 'Maintenance officer (0)' }));
    expect(screen.getByText('No users with this role.')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Fleet manager (1)' }));
    expect(screen.getAllByTestId('user-row')).toHaveLength(1);
  });

  it('US-02: creates a user, after checking the form', async () => {
    let body: unknown;
    stub({
      'POST /users': async (request) => {
        body = await request.json();
        return json({ id: 'u3', email: 'can@campus.edu.tr', fullName: 'Can Kaya', role: 'MAINTENANCE_OFFICER' }, 201);
      },
    });
    const user = renderPage();
    await user.click(await screen.findByRole('button', { name: 'Add user' }));
    await user.click(screen.getByRole('button', { name: 'Create user' }));
    expect(screen.getByText('Enter a valid email address.')).toBeInTheDocument();
    expect(body).toBeUndefined();

    await user.type(screen.getByLabelText('Full name'), 'Can Kaya');
    await user.type(screen.getByLabelText('Email'), 'can@campus.edu.tr');
    await user.selectOptions(screen.getByLabelText('Role'), 'Maintenance officer');
    await user.type(screen.getByLabelText('First password'), 'first-pass-1');
    await user.click(screen.getByRole('button', { name: 'Create user' }));
    expect(await screen.findByText('Can Kaya can sign in as maintenance officer with can@campus.edu.tr.')).toBeInTheDocument();
    expect(screen.getAllByTestId('user-row')).toHaveLength(3);
    expect(body).toEqual({ fullName: 'Can Kaya', email: 'can@campus.edu.tr', role: 'MAINTENANCE_OFFICER', password: 'first-pass-1' });
  });

  it('US-02 AC2: shows that the email is already in use', async () => {
    stub({ 'POST /users': () => json({ title: 'Email already in use', status: 409, code: 'DUPLICATE_EMAIL', detail: 'A user with elif.demir@campus.edu.tr already exists.' }, 409) });
    const user = renderPage();
    await user.click(await screen.findByRole('button', { name: 'Add user' }));
    await user.type(screen.getByLabelText('Full name'), 'Elif Demir');
    await user.type(screen.getByLabelText('Email'), ELIF.email);
    await user.type(screen.getByLabelText('First password'), 'first-pass-1');
    await user.click(screen.getByRole('button', { name: 'Create user' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('already exists');
    await user.click(screen.getByRole('button', { name: 'Cancel' }));
    expect(screen.queryByLabelText('Full name')).not.toBeInTheDocument();
  });

  it('US-04: verifying the licence lets the driver drive', async () => {
    stub({ 'POST /drivers/u1/licenses/l1/verify': () => json({ ...D1, verified: true }) });
    const user = renderPage();
    await user.click(await screen.findByRole('button', { name: 'View Elif Demir' }));
    expect(await screen.findByText('Cannot drive')).toBeInTheDocument();
    const cards = screen.getAllByTestId('license');
    expect(within(cards[0]!).getByText('Not verified')).toBeInTheDocument();
    // An expired licence does not count, even though it was verified once.
    expect(within(cards[1]!).getByText('Expired')).toBeInTheDocument();
    expect(within(cards[1]!).queryByRole('button')).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: /Mark as verified/ }));
    expect(await screen.findByText('Can drive')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /Mark as verified/ })).not.toBeInTheDocument();
  });

  it('US-03: adds a licence that starts as not verified, and shows a duplicate', async () => {
    let body: unknown;
    let answer: () => Response = () => json({ title: 'Licence already registered', status: 409, detail: 'Licence number 654321 is already registered.' }, 409);
    stub({
      'GET /drivers/u1': () => json({ ...PROFILE, licenses: [] }),
      'POST /drivers/u1/licenses': async (request) => {
        body = await request.json();
        return answer();
      },
    });
    const user = renderPage('?user=u1');
    expect(await screen.findByText('No licence on file.')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: '+ Add licence' }));
    await user.click(screen.getByRole('button', { name: 'Save licence' }));
    expect(screen.getByText('Choose the class.')).toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText('Class'), 'B');
    await user.type(screen.getByLabelText('Licence number'), '654321');
    await user.type(screen.getByLabelText('Issued'), '2024-01-10');
    await user.type(screen.getByLabelText('Expires'), '2099-01-10');
    await user.click(screen.getByRole('button', { name: 'Save licence' }));
    expect(await screen.findByRole('alert')).toHaveTextContent('already registered');

    answer = () => json({ ...D1, id: 'l2', licenseClass: 'B' }, 201);
    await user.click(screen.getByRole('button', { name: 'Save licence' }));
    expect(await screen.findByText('Class B')).toBeInTheDocument();
    expect(screen.getByText('Not verified')).toBeInTheDocument();
    expect(body).toEqual({ licenseClass: 'B', licenseNumber: '654321', issuedAt: '2024-01-10', expiresAt: '2099-01-10' });
  });

  it('sets a new password for a user who forgot the old one', async () => {
    let body: unknown;
    let answer = () => json({ title: 'Validation error', status: 400, code: 'VALIDATION_ERROR', detail: '1 field is invalid.', errors: [{ field: 'password', message: 'password must not be blank.' }] }, 400);
    stub({
      'PUT /users/u1/password': async (request) => {
        body = await request.json();
        return answer();
      },
    });
    const user = renderPage('?user=u1');
    await user.click(await screen.findByRole('button', { name: 'Set new password' }));
    await user.type(screen.getByLabelText('New password', { selector: 'input' }), 'short');
    await user.click(screen.getByRole('button', { name: 'Save password' }));
    expect(screen.getByText('The password needs at least 8 characters.')).toBeInTheDocument();
    expect(body).toBeUndefined();

    await user.type(screen.getByLabelText('New password', { selector: 'input' }), '-but-now-long');
    await user.click(screen.getByRole('button', { name: 'Save password' }));
    expect(await screen.findByText('password must not be blank.')).toBeInTheDocument();
    expect(body).toEqual({ password: 'short-but-now-long' });

    answer = () => new Response(null, { status: 204 });
    await user.click(screen.getByRole('button', { name: 'Save password' }));
    expect(await screen.findByText('Password changed')).toBeInTheDocument();
    expect(screen.queryByLabelText('New password', { selector: 'input' })).not.toBeInTheDocument();
  });

  it('shows server problems and connection errors', async () => {
    stub({ 'GET /users': () => json({ title: 'Forbidden', status: 403, detail: 'Your role cannot list users.' }, 403) });
    renderPage();
    expect(await screen.findByRole('alert')).toHaveTextContent('Your role cannot list users.');
  });
});

describe('user and licence rules', () => {
  it('checks the limits of NewUser and NewLicense', () => {
    expect(Object.keys(validateUser({ fullName: 'A', email: 'x', role: 'STAFF', department: '', password: 'short' }))).toEqual(['fullName', 'email', 'password']);
    const ok = { licenseClass: 'B', licenseNumber: '123', issuedAt: '2024-01-01', expiresAt: '2034-01-01' } as const;
    expect(validateLicense(ok, '2026-12-23')).toEqual({});
    expect(validateLicense({ ...ok, expiresAt: '2026-12-22' }, '2026-12-23').expiresAt).toBe('This licence has already expired.');
    expect(validateLicense({ ...ok, issuedAt: '2027-01-01' }, '2026-12-23').issuedAt).toBe('The issue date cannot be in the future.');
    expect(validateLicense({ ...ok, licenseNumber: 'ÇĞ 12-34' }, '2026-12-23')).toEqual({});
    expect(validateLicense({ ...ok, licenseNumber: '12.34/5' }, '2026-12-23').licenseNumber).toBe('Use only letters, digits, spaces and hyphens.');
    expect(validateLicense({ ...ok, licenseNumber: '- -' }, '2026-12-23').licenseNumber).toBe('Use only letters, digits, spaces and hyphens.');
    expect(isExpired({ ...D1, expiresAt: '2026-12-23', licenseClass: 'B' }, '2026-12-23')).toBe(false);
  });
});
