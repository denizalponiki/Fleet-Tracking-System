import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, useLocation } from 'react-router-dom';
import { ROUTER_FUTURE } from '../App';
import type { Role } from '../api/client';
import { Sidebar } from './Sidebar';

function Path() {
  return <p data-testid="path">{useLocation().pathname}</p>;
}

function renderSidebar(role: Role, path: string) {
  render(
    <MemoryRouter initialEntries={[path]} future={ROUTER_FUTURE}>
      <Path />
      <Sidebar role={role} onSignOut={() => undefined} />
    </MemoryRouter>,
  );
}

const links = () => screen.getAllByRole('link').map((a) => a.textContent);
const current = () => screen.getAllByRole('link', { current: 'page' }).map((a) => a.textContent);
const press = (name: string) => userEvent.click(screen.getByRole('link', { name }));

describe('Sidebar', () => {
  it('starts with the sub items closed when the page has none', () => {
    renderSidebar('FLEET_MANAGER', '/dashboard');
    expect(links()).toEqual(['Dashboard', 'Vehicles', 'Reservations', 'Users & licences', 'Reports']);
  });

  it('opens the sub items of the pressed item and closes the others', async () => {
    renderSidebar('FLEET_MANAGER', '/dashboard');
    await press('Vehicles');
    expect(screen.getByTestId('path')).toHaveTextContent('/vehicles');
    expect(links()).toEqual(['Dashboard', 'Vehicles', 'Fuel history', 'Reservations', 'Users & licences', 'Reports']);

    await press('Reports');
    expect(links()).toEqual(['Dashboard', 'Vehicles', 'Reservations', 'Users & licences', 'Reports', 'Cost', 'Carbon footprint', 'Utilisation']);
    expect(current()).toEqual(['Cost']);

    await press('Dashboard');
    expect(links()).toHaveLength(5);
  });

  it('closes and opens the list when the current item is pressed again', async () => {
    renderSidebar('FLEET_MANAGER', '/reports/carbon');
    expect(current()).toEqual(['Carbon footprint']);
    await press('Reports');
    expect(screen.queryByRole('link', { name: 'Cost' })).not.toBeInTheDocument();
    expect(screen.getByTestId('path')).toHaveTextContent('/reports/carbon');
    await press('Reports');
    expect(current()).toEqual(['Carbon footprint']);
  });

  it('the arrow opens the list without leaving the page', async () => {
    renderSidebar('STAFF', '/trips/new');
    const arrow = screen.getByRole('button', { name: 'My reservations submenu' });
    expect(arrow).toHaveAttribute('aria-expanded', 'false');
    await userEvent.click(arrow);
    expect(arrow).toHaveAttribute('aria-expanded', 'true');
    expect(screen.getByRole('link', { name: 'Pickup checklist' })).toBeInTheDocument();
    expect(screen.getByTestId('path')).toHaveTextContent('/trips/new');
  });

  it('goes from a sub item back to the page of its parent', async () => {
    renderSidebar('STAFF', '/handover/return');
    expect(current()).toEqual(['Return checklist']);
    await press('My reservations');
    expect(screen.getByTestId('path')).toHaveTextContent('/reservations');
    expect(screen.getByRole('link', { name: 'Return checklist' })).toBeInTheDocument();
  });
});
