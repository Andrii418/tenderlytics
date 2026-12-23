const numbers = new Intl.NumberFormat("pl-PL");
const money = new Intl.NumberFormat("pl-PL", {
  style: "currency",
  currency: "PLN",
  maximumFractionDigits: 0,
});
const days = new Intl.DateTimeFormat("pl-PL", { day: "numeric", month: "long", year: "numeric" });
const moments = new Intl.DateTimeFormat("pl-PL", {
  day: "numeric",
  month: "short",
  hour: "2-digit",
  minute: "2-digit",
});
const plural = new Intl.PluralRules("pl-PL");
const DAY = 86_400_000;

type Forms = [one: string, few: string, many: string];

export const count = (value: number) => numbers.format(value);
export const amount = (value: number) => money.format(value);
export const percent = (share: number) => `${Math.round(share * 100)}%`;
export const day = (value: string) => days.format(new Date(value));
export const moment = (value: string) => moments.format(new Date(value));

export function countOf(value: number, [one, few, many]: Forms): string {
  const form = { one, few, many, zero: many, two: few, other: many }[plural.select(value)];
  return `${count(value)} ${form}`;
}

export const OFFERS: Forms = ["oferta", "oferty", "ofert"];
export const TENDERS: Forms = ["przetarg", "przetargi", "przetargów"];
export const PARTS: Forms = ["część", "części", "części"];

export function timeLeft(deadline: string, now = Date.now()): string {
  const left = new Date(deadline).getTime() - now;
  if (left <= 0) return "termin minął";
  if (left < DAY) return `zostało ${countOf(Math.max(1, Math.floor(left / 3_600_000)), ["godzina", "godziny", "godzin"])}`;
  return `zostało ${countOf(Math.floor(left / DAY), ["dzień", "dni", "dni"])}`;
}
