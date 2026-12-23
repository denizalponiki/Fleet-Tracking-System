import { useEffect, useState } from 'react';
import { problemMessage } from '../api/problem';

export type LoadState<T> = { state: 'loading' } | { state: 'error'; title: string; detail: string } | { state: 'done'; data: T };

/** An answer usually arrives sooner than this, and then the page goes from the old data to the new without a jump. */
export const LOADING_DELAY_MS = 400;

/** Calls `show` only when the wait gets noticeable; the returned function cancels it. */
export function showLoadingLater(show: () => void): () => void {
  const timer = setTimeout(show, LOADING_DELAY_MS);
  return () => clearTimeout(timer);
}

/** Runs a GET when `request` changes (wrap it in useCallback) and ignores answers that arrive too late. */
export function useLoad<T>(request: () => Promise<{ data?: T; error?: unknown }>, fallback: string): LoadState<T> {
  const [load, setLoad] = useState<LoadState<T>>({ state: 'loading' });
  useEffect(() => {
    let active = true;
    const cancelLoading = showLoadingLater(() => setLoad({ state: 'loading' }));
    const finish = (next: LoadState<T>) => {
      if (!active) return;
      cancelLoading();
      setLoad(next);
    };
    request()
      .then(({ data, error }) => finish(data !== undefined ? { state: 'done', data } : { state: 'error', ...problemMessage(error, fallback) }))
      .catch(() => finish({ state: 'error', title: 'Server not reachable', detail: 'Check your connection and try again.' }));
    return () => {
      active = false;
      cancelLoading();
    };
  }, [request, fallback]);
  return load;
}
