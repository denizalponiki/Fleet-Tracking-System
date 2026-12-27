import { api } from '../api/client';
import type { CarbonReport, CostReport, Period, UtilizationReport } from './reports';

/** The reports also exist as CSV (ADR-006), so the JSON version is asked for explicitly. */
const JSON_ONLY = { Accept: 'application/json' };

type Result<T> = { data?: T; error?: unknown };

/** The contract types a 200 as `Report | string` (JSON or CSV); a text body is not a report. */
function asReport<T>({ data, error }: { data?: T | string; error?: unknown }): Result<T> {
  return typeof data === 'string' ? { error } : { data, error };
}

export async function getCostReport(period: Period): Promise<Result<CostReport>> {
  return asReport(await api.GET('/reports/cost', { params: { query: period }, headers: JSON_ONLY }));
}

export async function getCarbonReport(period: Period): Promise<Result<CarbonReport>> {
  return asReport(await api.GET('/reports/carbon', { params: { query: period }, headers: JSON_ONLY }));
}

export async function getUtilizationReport(period: Period): Promise<Result<UtilizationReport>> {
  return asReport(await api.GET('/reports/utilization', { params: { query: period }, headers: JSON_ONLY }));
}
