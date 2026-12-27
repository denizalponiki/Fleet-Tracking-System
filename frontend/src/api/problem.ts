import { plainText } from '../components/labels';
import type { Problem } from './client';

/** Text shown to the user for an RFC 9457 problem (ADR-003): the API's title and detail, never a stack trace. */
export function problemMessage(problem: unknown, fallback = 'Something went wrong. Please try again.'): {
  title: string;
  detail: string;
  code?: string;
} {
  if (problem && typeof problem === 'object') {
    const p = problem as Partial<Problem>;
    if (typeof p.title === 'string' || typeof p.detail === 'string') {
      return { title: p.title ?? 'Request failed', detail: p.detail ? plainText(p.detail) : fallback, code: p.code };
    }
  }
  return { title: 'Request failed', detail: fallback };
}

/** Field-level validation errors of a 400 problem (`Problem.errors`), keyed by field name. */
export function problemFieldErrors(problem: unknown): Record<string, string> {
  const result: Record<string, string> = {};
  const errors = (problem as Partial<Problem> | null)?.errors;
  if (Array.isArray(errors)) {
    for (const e of errors) {
      if (e && typeof e.field === 'string' && typeof e.message === 'string' && !(e.field in result)) {
        result[e.field] = e.message;
      }
    }
  }
  return result;
}
