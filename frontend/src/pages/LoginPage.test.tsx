import { act, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { api } from '../api/client';
import { AuthProvider } from '../auth/AuthContext';
import { useAuth } from '../auth/useAuth';
import { ProtectedRoute } from '../auth/ProtectedRoute';
import { AppShell } from '../layout/AppShell';
import { ROUTER_FUTURE } from '../App';
import { LoginPage } from './LoginPage';
import { validateLogin } from './login';

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': status >= 400 ? 'application/problem+json' : 'application/json' },
  });
}

const TOKEN = (role: string) =>
  json({ accessToken: 't', tokenType: 'Bearer', expiresIn: 3600, user: { id: 'u1', email: 'elif.demir@campus.edu.tr', fullName: 'Elif Demir', role } });

function Probe() {
  const { user } = useAuth();
  return (
    <button type="button" onClick={() => void api.GET('/me')}>
      call API as {user?.fullName}
    </button>
  );
}

function renderAt(path: string, mockRolePicker = false) {
  return render(
    <MemoryRouter initialEntries={[path]} future={ROUTER_FUTURE}>
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<LoginPage mockRolePicker={mockRolePicker} />} />
          <Route element={<ProtectedRoute />}>
            <Route element={<AppShell />}>
              <Route path="/trips/new" element={<Probe />} />
              <Route path="/rides" element={<p>Ride matches page</p>} />
              <Route path="/dashboard" element={<p>Dashboard page</p>} />
            </Route>
          </Route>
        </Routes>
      </AuthProvider>
    </MemoryRouter>,
  );
}

async function fill(email: string, password: string) {
  if (email) await userEvent.type(screen.getByLabelText('Email'), email);
  if (password) await userEvent.type(screen.getByLabelText('Password'), password);
  await userEvent.click(screen.getByRole('button', { name: 'Sign in' }));
}

afterEach(() => vi.unstubAllGlobals());

describe('validateLogin', () => {
  it('mirrors LoginRequest: email format and password of at least 8 characters', () => {
    expect(validateLogin('', '')).toEqual({ email: 'Enter your email address.', password: 'Enter your password.' });
    expect(validateLogin('elif', 'short')).toEqual({
      email: 'Enter a valid email address.',
      password: 'The password has at least 8 characters.',
    });
    expect(validateLogin(' elif.demir@campus.edu.tr ', 'secret123')).toEqual({});
  });
});

describe('LoginPage (US-38)', () => {
  it('shows field errors and sends no request when the input is invalid', async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal('fetch', fetchMock);
    renderAt('/login');
    await fill('elif', 'short');
    expect(screen.getByLabelText('Email')).toHaveAccessibleDescription('Enter a valid email address.');
    expect(screen.getByLabelText('Password')).toHaveAccessibleDescription('The password has at least 8 characters.');
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it('AC1: a STAFF user sees request, reservations, handover and fuel menus but not reports', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(TOKEN('STAFF')));
    renderAt('/login');
    await fill('elif.demir@campus.edu.tr', 'secret123');
    const nav = await screen.findByRole('navigation', { name: 'Main' });
    for (const item of ['New trip request', 'My reservations', 'Pickup checklist', 'Return checklist', 'Fuel receipts']) {
      expect(nav).toHaveTextContent(item);
    }
    expect(nav).not.toHaveTextContent('Reports');
    expect(nav).not.toHaveTextContent('Dashboard');
  });

  it('AC2: a missing token sends a protected page to login, and sign-in returns to that page', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(TOKEN('STAFF')));
    renderAt('/rides');
    expect(screen.getByRole('heading', { name: 'FTS' })).toBeInTheDocument();
    await fill('elif.demir@campus.edu.tr', 'secret123');
    expect(await screen.findByText('Ride matches page')).toBeInTheDocument();
  });

  it('AC2: an expired token (401) signs the user out and explains why', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(TOKEN('STAFF'))
      .mockResolvedValueOnce(json({ type: 'about:blank', title: 'Unauthorized', status: 401, code: 'UNAUTHORIZED', detail: 'Token expired.' }, 401));
    vi.stubGlobal('fetch', fetchMock);
    renderAt('/login');
    await fill('elif.demir@campus.edu.tr', 'secret123');
    await userEvent.click(await screen.findByRole('button', { name: /call API as Elif Demir/ }));
    expect(await screen.findByText('Your session has expired')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Sign in' })).toBeInTheDocument();
  });

  it('shows the API error for wrong credentials without signing out logic', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(json({ type: 'about:blank', title: 'Invalid credentials', status: 401, code: 'INVALID_CREDENTIALS', detail: 'Email or password is wrong.' }, 401)),
    );
    renderAt('/login');
    await fill('elif.demir@campus.edu.tr', 'wrongpass1');
    expect(await screen.findByRole('alert')).toHaveTextContent('Email or password is wrong.');
  });

  it('with the mock role picker, signs in as the chosen role', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(TOKEN('STAFF')));
    renderAt('/login', true);
    await userEvent.selectOptions(screen.getByLabelText('Role (Prism mock only)'), 'FLEET_MANAGER');
    await fill('elif.demir@campus.edu.tr', 'secret123');
    expect(await screen.findByText('Dashboard page')).toBeInTheDocument();
  });

  it('moves focus to the first invalid field', async () => {
    vi.stubGlobal('fetch', vi.fn());
    renderAt('/login');
    await fill('', 'secret123');
    await waitFor(() => expect(screen.getByLabelText('Email')).toHaveFocus());
  });

  it('shows field errors returned by the API (400 Problem.errors) next to the fields', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        json(
          {
            type: 'about:blank',
            title: 'Validation failed',
            status: 400,
            code: 'VALIDATION_ERROR',
            errors: [{ field: 'email', message: 'Use your institutional email address.' }],
          },
          400,
        ),
      ),
    );
    renderAt('/login');
    await fill('elif@gmail.com', 'secret123');
    expect(await screen.findByText('Use your institutional email address.')).toBeInTheDocument();
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  it('says so when the server cannot be reached', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')));
    renderAt('/login');
    await fill('elif.demir@campus.edu.tr', 'secret123');
    expect(await screen.findByRole('alert')).toHaveTextContent('Server not reachable');
  });

  it('signs out when the token runs out (TokenResponse.expiresIn)', async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(json({ accessToken: 't', tokenType: 'Bearer', expiresIn: 60, user: { id: 'u1', email: 'e@campus.edu.tr', fullName: 'Elif Demir', role: 'STAFF' } })),
    );
    renderAt('/login');
    await fill('elif.demir@campus.edu.tr', 'secret123');
    await screen.findByRole('navigation', { name: 'Main' });
    await act(async () => {
      vi.advanceTimersByTime(60_000);
    });
    expect(await screen.findByText('Your session has expired')).toBeInTheDocument();
    vi.useRealTimers();
  });

  it('hides the role picker unless it is enabled', () => {
    renderAt('/login');
    expect(screen.queryByLabelText('Role (Prism mock only)')).not.toBeInTheDocument();
  });
});
