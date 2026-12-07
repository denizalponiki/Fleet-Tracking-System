import createClient, { type Middleware } from 'openapi-fetch';
import type { components, paths } from './schema';

export type Schemas = components['schemas'];
export type Role = Schemas['Role'];
export type User = Schemas['User'];
export type Problem = Schemas['Problem'];

/** Base URL of the API. The browser always calls the same origin; Vite or Nginx forwards /api/v1. */
export const API_BASE_URL = '/api/v1';

let accessToken: string | null = null;

/** The JWT is kept in memory only (ADR-005); a page reload signs the user out. */
export function setAccessToken(token: string | null): void {
  accessToken = token;
}

const authMiddleware: Middleware = {
  onRequest({ request }) {
    if (accessToken) {
      request.headers.set('Authorization', `Bearer ${accessToken}`);
    }
    return request;
  },
};

// Absolute URL on the current origin (fetch's Request needs one outside the browser, e.g. in tests).
export const api = createClient<paths>({
  baseUrl: `${globalThis.location?.origin ?? ''}${API_BASE_URL}`,
  // Look up fetch on every call so tests can replace it.
  fetch: (request) => globalThis.fetch(request),
});
api.use(authMiddleware);
