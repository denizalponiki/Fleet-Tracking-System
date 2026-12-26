import { useEffect, useRef, useState } from 'react';
import { problemMessage } from '../api/problem';

export type LoadState<T> = { state: 'loading' } | { state: 'error'; title: string; detail: string; retry: () => void } | { state: 'done'; data: T };

/** An answer usually arrives sooner than this, and then the page goes from the old data to the new without a jump. */
export const LOADING_DELAY_MS = 400;

/** Calls `show` only when the wait gets noticeable; the returned function cancels it. */
export function showLoadingLater(show: () => void): () => void {
  const timer = setTimeout(show, LOADING_DELAY_MS);
  return () => clearTimeout(timer);
}

/**
 * Runs a GET when `request` changes (wrap it in useCallback) and ignores answers that arrive too late.
 * When only `version` goes up, the data is renewed in the background: no loading text, and the old data stays if it fails.
 */
export function useLoad<T>(request: () => Promise<{ data?: T; error?: unknown }>, fallback: string, version = 0): LoadState<T> {
  const [load, setLoad] = useState<LoadState<T>>({ state: 'loading' });
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let active = true;
    const cancelLoading = showLoadingLater(() => setLoad({ state: 'loading' }));
    const finish = (next: LoadState<T>) => {
      if (!active) return;
      cancelLoading();
      setLoad(next);
    };
    const retry = () => setAttempt((n) => n + 1);
    request()
      .then(({ data, error }) => finish(data !== undefined ? { state: 'done', data } : { state: 'error', ...problemMessage(error, fallback), retry }))
      .catch(() => finish({ state: 'error', title: 'Server not reachable', detail: 'Check your connection and try again.', retry }));
    return () => {
      active = false;
      cancelLoading();
    };
  }, [request, fallback, attempt]);

  const shownVersion = useRef(version);
  useEffect(() => {
    if (shownVersion.current === version) return;
    shownVersion.current = version;
    let active = true;
    request()
      .then(({ data }) => {
        if (active && data !== undefined) setLoad({ state: 'done', data });
      })
      .catch(() => {
        // The next version tries again.
      });
    return () => {
      active = false;
    };
  }, [request, version]);
  return load;
}
