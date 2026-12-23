import { useMemo } from 'react';
import { useSearchParams } from 'react-router-dom';
import { periodFromQuery, type Period } from './reports';

/** The selected report period, stored in the URL as ?from=…&to=… next to any other parameter. */
export function usePeriod(): { period: Period; setPeriod: (period: Period) => void; search: string } {
  const [query, setQuery] = useSearchParams();
  const { from, to } = periodFromQuery(query);
  const period = useMemo(() => ({ from, to }), [from, to]);
  return { period, setPeriod: (next) => setQuery((current) => ({ ...Object.fromEntries(current), ...next })), search: `?${new URLSearchParams(period).toString()}` };
}
