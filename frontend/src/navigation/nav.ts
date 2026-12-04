import type { Role } from '../api/client';

export type NavItem = {
  label: string;
  to: string;
  /** Indented child of the item above it in the sidebar. */
  sub?: boolean;
};

/** Sidebar items per role, as in the Figma sidebars (docs/ui_ux_flow_and_dashboard.md §2 and §6). */
export const NAV_BY_ROLE: Record<Role, NavItem[]> = {
  STAFF: [
    { label: 'New trip request', to: '/trips/new' },
    { label: 'My reservations', to: '/reservations' },
    { label: 'Ride matches', to: '/rides' },
    { label: 'Fuel receipts', to: '/fuel-receipts' },
  ],
  MAINTENANCE_OFFICER: [
    { label: 'Alerts', to: '/maintenance/alerts' },
    { label: 'Calendar', to: '/maintenance/calendar' },
    { label: 'Record service', to: '/maintenance/records/new' },
  ],
  FLEET_MANAGER: [
    { label: 'Dashboard', to: '/dashboard' },
    { label: 'Vehicles', to: '/vehicles' },
    { label: 'Reservations', to: '/reservations' },
    { label: 'Users & licences', to: '/users' },
    { label: 'Reports', to: '/reports/cost' },
    { label: 'Cost', to: '/reports/cost', sub: true },
    { label: 'Carbon footprint', to: '/reports/carbon', sub: true },
    { label: 'Utilisation', to: '/reports/utilization', sub: true },
  ],
};

export const ROLE_LABEL: Record<Role, string> = {
  STAFF: 'Staff',
  MAINTENANCE_OFFICER: 'Maintenance officer',
  FLEET_MANAGER: 'Fleet manager',
};

/** First page after sign-in. */
export function homePath(role: Role): string {
  return NAV_BY_ROLE[role][0].to;
}

/** Whether a path belongs to the role's navigation (client-side only; the backend enforces access). */
export function canAccess(role: Role, path: string): boolean {
  return NAV_BY_ROLE[role].some((item) => path === item.to || path.startsWith(`${item.to}/`));
}
