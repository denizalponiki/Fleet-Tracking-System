import { useEffect, useState } from 'react';
import { problemMessage } from '../api/problem';

export type LoadState<T> = { state: 'loading' } | { state: 'error'; title: string; detail: string } | { state: 'done'; data: T };

/** Runs a GET when `request` changes (wrap it in useCallback) and ignores answers that arrive too late. */
export function useLoad<T>(request: () => Promise<{ data?: T; error?: unknown }>, fallback: string): LoadState<T> {
  const [load, setLoad] = useState<LoadState<T>>({ state: 'loading' });
  useEffect(() => {
    let active = true;
    setLoad({ state: 'loading' });
    request()
      .then(({ data, error }) => {
        if (!active) return;
        if (data !== undefined) setLoad({ state: 'done', data });
        else setLoad({ state: 'error', ...problemMessage(error, fallback) });
      })
      .catch(() => active && setLoad({ state: 'error', title: 'Server not reachable', detail: 'Check your connection and try again.' }));
    return () => {
      active = false;
    };
  }, [request, fallback]);
  return load;
}
