import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { App, ROUTER_FUTURE } from './App';
import { api } from './api/client';
import { AuthProvider } from './auth/AuthContext';

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': status >= 400 ? 'application/problem+json' : 'application/json' },
  });
}

function renderApp(path = '/') {
  return render(
    <MemoryRouter initialEntries={[path]} future={ROUTER_FUTURE}>
      <AuthProvider>
        <App />
      </AuthProvider>
    </MemoryRouter>,
  );
}

async function signIn() {
  await userEvent.type(screen.getByLabelText('Email'), 'elif.demir@campus.edu.tr');
  await userEvent.type(screen.getByLabelText('Password'), 'secret123');
  await userEvent.click(screen.getByRole('button', { name: 'Sign in' }));
}

afterEach(() => vi.unstubAllGlobals());

describe('App', () => {
  it('sends signed-out users to the login page', () => {
    renderApp('/maintenance/alerts');
    expect(screen.getByRole('button', { name: 'Sign in' })).toBeInTheDocument();
  });

  it('shows the role menu after sign-in and sends the token on later calls', async () => {
    const fetchMock = vi.fn().mockImplementation(async () =>
      jsonResponse({
        accessToken: 'token-1',
        tokenType: 'Bearer',
        expiresIn: 3600,
        user: { id: '5a8c3e10-0000-4000-8000-000000000001', email: 'm@campus.edu.tr', fullName: 'Maintenance Officer', role: 'MAINTENANCE_OFFICER' },
      }),
    );
    vi.stubGlobal('fetch', fetchMock);
    renderApp('/login');
    await signIn();

    expect(await screen.findByRole('heading', { name: 'Maintenance alerts' })).toBeInTheDocument();
    const nav = screen.getByRole('navigation', { name: 'Main' });
    expect(nav).toHaveTextContent('Calendar');
    expect(nav).not.toHaveTextContent('New trip request');
    expect(screen.getByText('MAINTENANCE_OFFICER')).toBeInTheDocument();

    const login = fetchMock.mock.calls[0]![0] as Request;
    expect(login.url).toMatch(/\/api\/v1\/auth\/login$/);
    expect(login.headers.get('Authorization')).toBeNull();

    // The maintenance screen also polls its alerts, so look the calls up by URL instead of position.
    const meCalls = () => fetchMock.mock.calls.map(([r]) => r as Request).filter((r) => r.url.endsWith('/api/v1/me'));
    await api.GET('/me');
    const me = meCalls()[0]!;
    expect(me.headers.get('Authorization')).toBe('Bearer token-1');

    await userEvent.click(screen.getByRole('button', { name: 'Log out' }));
    await screen.findByRole('button', { name: 'Sign in' });
    await api.GET('/me');
    const afterSignOut = meCalls()[1]!;
    expect(afterSignOut.headers.get('Authorization')).toBeNull();
  });

  it('shows the API message when sign-in fails', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        jsonResponse({ type: 'about:blank', title: 'Invalid credentials', status: 401, code: 'INVALID_CREDENTIALS', detail: 'Email or password is wrong.' }, 401),
      ),
    );
    renderApp('/login');
    await signIn();
    expect(await screen.findByRole('alert')).toHaveTextContent('Email or password is wrong.');
  });

  it('signs out back to the login page', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        jsonResponse({ accessToken: 't', tokenType: 'Bearer', expiresIn: 3600, user: { id: 'u1', email: 'e@campus.edu.tr', fullName: 'Elif Demir', role: 'STAFF' } }),
      ),
    );
    renderApp('/login');
    await signIn();
    await screen.findByRole('heading', { name: 'New trip request' });
    await userEvent.click(screen.getByRole('button', { name: 'Log out' }));
    expect(await screen.findByRole('button', { name: 'Sign in' })).toBeInTheDocument();
  });
});
