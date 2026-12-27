import { createContext, useContext } from 'react';
import type { Role } from '../api/client';

/** ADR-006: the web app polls the open-alert count every 60 seconds; there is no push channel. */
export const ALERT_POLL_MS = 60_000;

/** Roles that see the alert badge (docs/openapi.yaml, listMaintenanceAlerts). */
export const ALERT_ROLES: readonly Role[] = ['MAINTENANCE_OFFICER', 'FLEET_MANAGER'];

export type OpenAlerts = {
  /** Open alerts, or null before the first answer or for roles without the badge. */
  count: number | null;
  /** Goes up with every later answer, so a page can reload what it shows together with the count. */
  version: number;
  /** Ask again now, e.g. after a service record resolved alerts. */
  refresh: () => void;
};

export const OpenAlertsContext = createContext<OpenAlerts>({ count: null, version: 0, refresh: () => {} });

export function useOpenAlerts(): OpenAlerts {
  return useContext(OpenAlertsContext);
}
