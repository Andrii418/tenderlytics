import { type Forms, t } from "./text";

const DAY = 86_400_000;
const MONTH_DAYS = 30;

export const count = (value: number) => new Intl.NumberFormat(t.locale).format(value);
export const percent = (share: number) => `${Math.round(share * 100)}%`;

export const amount = (value: number) =>
  new Intl.NumberFormat(t.locale, { style: "currency", currency: "PLN", maximumFractionDigits: 0 }).format(value);

export const day = (value: string) =>
  new Intl.DateTimeFormat(t.locale, { day: "numeric", month: "long", year: "numeric" }).format(new Date(value));

export const moment = (value: string) =>
  new Intl.DateTimeFormat(t.locale, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" }).format(
    new Date(value),
  );

export function countOf(value: number, [one, few, many]: Forms): string {
  const forms = { one, few, many, zero: many, two: few, other: many };
  return `${count(value)} ${forms[new Intl.PluralRules(t.locale).select(value)]}`;
}

export function timeLeft(deadline: string, now = Date.now()): string {
  const left = new Date(deadline).getTime() - now;
  if (left <= 0) return t.timeIsUp;
  if (left < DAY) return t.timeLeft(countOf(Math.max(1, Math.floor(left / 3_600_000)), t.hours));
  return t.timeLeft(countOf(Math.floor(left / DAY), t.days));
}

export const daysBetween = (start: string, end: string) =>
  Math.round((new Date(end).getTime() - new Date(start).getTime()) / DAY);

export const period = (days: number) =>
  days >= 2 * MONTH_DAYS && days % MONTH_DAYS === 0
    ? new Intl.NumberFormat(t.locale, { style: "unit", unit: "month", unitDisplay: "long" }).format(days / MONTH_DAYS)
    : countOf(days, t.days);
