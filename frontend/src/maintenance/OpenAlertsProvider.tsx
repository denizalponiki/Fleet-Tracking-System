import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react';
import { api, type Role } from '../api/client';
import { ALERT_POLL_MS, ALERT_ROLES, OpenAlertsContext } from './openAlerts';

/** Polls `GET /maintenance/alerts?status=OPEN&size=1` and shares `page.totalElements` as the badge count. */
export function OpenAlertsProvider({ role, children }: { role: Role; children: ReactNode }) {
  const enabled = ALERT_ROLES.includes(role);
  const [count, setCount] = useState<number | null>(null);
  const [tick, setTick] = useState(0);
  const refresh = useCallback(() => setTick((t) => t + 1), []);

  useEffect(() => {
    if (!enabled) return;
    let active = true;
    api
      .GET('/maintenance/alerts', { params: { query: { status: 'OPEN', size: 1 } } })
      .then(({ data }) => {
        if (active && data) setCount(data.page.totalElements);
      })
      .catch(() => {
        // Keep the last known count; the next poll tries again.
      });
    return () => {
      active = false;
    };
  }, [enabled, tick]);

  useEffect(() => {
    if (!enabled) return;
    const id = setInterval(refresh, ALERT_POLL_MS);
    return () => clearInterval(id);
  }, [enabled, refresh]);

  const value = useMemo(() => ({ count: enabled ? count : null, refresh }), [enabled, count, refresh]);
  return <OpenAlertsContext.Provider value={value}>{children}</OpenAlertsContext.Provider>;
}
