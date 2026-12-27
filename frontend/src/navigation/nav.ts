import type { Role } from '../api/client';
import type { IconName } from '../components/Icon';

export type NavItem = {
  label: string;
  to: string;
  /** Top-level items show an icon; sub items are indented under their parent. */
  icon?: IconName;
  /** Indented child of the item above it in the sidebar. */
  sub?: boolean;
};

/** Sidebar items per role, as in the Figma sidebars (docs/ui_ux_flow_and_dashboard.md §2 and §6). */
export const NAV_BY_ROLE: Record<Role, NavItem[]> = {
  STAFF: [
    { label: 'New trip request', to: '/trips/new', icon: 'plus-circle' },
    { label: 'My reservations', to: '/reservations', icon: 'clipboard-list' },
    { label: 'Pickup checklist', to: '/handover/pickup', sub: true },
    { label: 'Return checklist', to: '/handover/return', sub: true },
    { label: 'Ride matches', to: '/rides', icon: 'users' },
    { label: 'Fuel receipts', to: '/fuel-receipts', icon: 'fuel' },
    { label: 'Expenses', to: '/expenses', icon: 'receipt' },
    { label: 'Report damage', to: '/damage-reports', icon: 'alert' },
  ],
  MAINTENANCE_OFFICER: [
    { label: 'Alerts', to: '/maintenance/alerts', icon: 'bell' },
    { label: 'Calendar', to: '/maintenance/calendar', icon: 'calendar' },
    { label: 'Record service', to: '/maintenance/records/new', icon: 'wrench' },
  ],
  FLEET_MANAGER: [
    { label: 'Dashboard', to: '/dashboard', icon: 'dashboard' },
    { label: 'Vehicles', to: '/vehicles', icon: 'car' },
    { label: 'Fuel history', to: '/fuel-history', sub: true },
    { label: 'Reservations', to: '/reservations', icon: 'clipboard-list' },
    { label: 'Users & licences', to: '/users', icon: 'id-card' },
    { label: 'Reports', to: '/reports/cost', icon: 'chart' },
    { label: 'Cost', to: '/reports/cost', sub: true },
    { label: 'Carbon footprint', to: '/reports/carbon', sub: true },
    { label: 'Utilisation', to: '/reports/utilization', sub: true },
  ],
};

export type NavGroup = { item: NavItem; children: NavItem[] };

/** Puts the indented items under the top-level item above them. */
export function navGroups(role: Role): NavGroup[] {
  const groups: NavGroup[] = [];
  for (const item of NAV_BY_ROLE[role]) {
    if (item.sub) groups[groups.length - 1]!.children.push(item);
    else groups.push({ item, children: [] });
  }
  return groups;
}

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
