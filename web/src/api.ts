import type {
  BuyerProfile,
  FilterOptions,
  Filters,
  Province,
  Report,
  TenderDetails,
  TenderPage,
  Track,
} from "./types";

export class ApiError extends Error {
  constructor(readonly status: number) {
    super(`The server answered ${status}`);
  }
}

export const isMissing = (error: unknown) =>
  error instanceof ApiError && (error.status === 404 || error.status === 422);

async function get<T>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`/api/${path}`, { signal });
  if (!response.ok) throw new ApiError(response.status);
  return response.json();
}

function query(filters: object): string {
  const parameters = new URLSearchParams();
  for (const [name, value] of Object.entries(filters)) {
    if (value) parameters.set(name, String(value));
  }
  return parameters.size ? `?${parameters}` : "";
}

export function feedAddress(filters: Partial<Filters> & { buyer?: number }): string {
  const { page, sort, ...chosen } = filters;
  return `${window.location.origin}/api/feed${query(chosen)}`;
}

export const getTenders = (filters: Filters, signal: AbortSignal) =>
  get<TenderPage>(`tenders${query(filters)}`, signal);
export const getBuyer = (id: number, signal: AbortSignal) => get<BuyerProfile>(`buyers/${id}`, signal);
export const getMap = (industry: string, signal: AbortSignal) => get<Province[]>(`map${query({ industry })}`, signal);
export const getTrack = () => get<Track>("track");

export const getTender = (id: string, signal: AbortSignal) =>
  get<TenderDetails>(`tenders/${encodeURIComponent(id)}`, signal);
export const getFilterOptions = () => get<FilterOptions>("filters");
export const getReport = () => get<Report>("report");
