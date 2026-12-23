import type { FilterOptions, Filters, Report, TenderDetails, TenderPage } from "./types";

export class ApiError extends Error {
  constructor(readonly status: number) {
    super(`The server answered ${status}`);
  }
}

async function get<T>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`/api/${path}`, { signal });
  if (!response.ok) throw new ApiError(response.status);
  return response.json();
}

export function getTenders(filters: Filters, signal: AbortSignal): Promise<TenderPage> {
  const parameters = new URLSearchParams();
  for (const [name, value] of Object.entries(filters)) {
    if (value) parameters.set(name, String(value));
  }
  return get(`tenders?${parameters}`, signal);
}

export const getTender = (id: string, signal: AbortSignal) =>
  get<TenderDetails>(`tenders/${encodeURIComponent(id)}`, signal);
export const getFilterOptions = () => get<FilterOptions>("filters");
export const getReport = () => get<Report>("report");
