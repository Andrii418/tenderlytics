import type {
  BuyerProfile,
  FilterOptions,
  Filters,
  Match,
  Province,
  Report,
  Tender,
  TenderDetails,
  TenderPage,
  Track,
  Words,
} from "./types";
import { language } from "./text";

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
  return `${window.location.origin}/api/feed${query({ ...chosen, lang: language === "pl" ? "" : language })}`;
}

export const MOST_CHOSEN = 100;

const chosenQuery = (ids: string[]) => new URLSearchParams(ids.map((id) => ["id", id]));

export const calendarAddress = (ids: string[]) =>
  `${window.location.origin}/api/calendar.ics?${chosenQuery(ids.slice(0, MOST_CHOSEN))}&lang=${language}`;

export async function getChosen(ids: string[], signal: AbortSignal): Promise<Tender[]> {
  const groups: string[][] = [];
  for (let start = 0; start < ids.length; start += MOST_CHOSEN) groups.push(ids.slice(start, start + MOST_CHOSEN));
  return (await Promise.all(groups.map((group) => get<Tender[]>(`chosen?${chosenQuery(group)}`, signal)))).flat();
}

export const getTenders = (filters: Filters, signal: AbortSignal) =>
  get<TenderPage>(`tenders${query(filters)}`, signal);
export const getBuyer = (id: number, signal: AbortSignal) => get<BuyerProfile>(`buyers/${id}`, signal);
export const getMap = (industry: string, signal: AbortSignal) => get<Province[]>(`map${query({ industry })}`, signal);
export const getTrack = () => get<Track>("track");
export const getMatches = () => get<Match[]>("matches");
export const getWords = () => get<Words>("words");

export const getTender = (id: string, signal: AbortSignal) =>
  get<TenderDetails>(`tenders/${encodeURIComponent(id)}`, signal);
export const getFilterOptions = () => get<FilterOptions>("filters");
export const getReport = () => get<Report>("report");
