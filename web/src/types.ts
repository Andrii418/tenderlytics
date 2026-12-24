import type { Language } from "./text";

export type Kind = "Works" | "Delivery" | "Services";
export type Sort = "chance" | "deadline" | "newest";

export type Source = "BZP" | "TED";
export type View = "all" | "company" | "saved";

export interface Option {
  id: string;
  name: Record<Language, string>;
  tenders?: number;
}

export interface FilterOptions {
  industries: Option[];
  provinces: Option[];
  kinds: Option[];
  sources: Option[];
}

export interface Names {
  industries: Map<string, string>;
  provinces: Map<string, string>;
  kinds: Map<string, string>;
}

export interface Match {
  id: string;
  title: string;
  city: string | null;
  cpv: string;
  province: string | null;
  kind: Kind;
  source: Source;
  chance: number;
}

export type Words = Record<string, [rarity: number, categories: Record<string, number>]>;

export interface Tender {
  id: string;
  title: string;
  buyer: string;
  city: string | null;
  province: string | null;
  kind: Kind;
  industry: string | null;
  published: string;
  deadline: string | null;
  first_deadline: string | null;
  parts: number;
  source: Source;
  chance: number | null;
}

export interface TenderPage {
  total: number;
  page: number;
  pages: number;
  tenders: Tender[];
}

export interface TenderPart {
  part: number;
  description: string | null;
  duration: number | null;
  price_weight: number | null;
  deposit: number | null;
  chance: number | null;
  offers: number | null;
  cancelled: boolean | null;
  winning: number | null;
  low: number | null;
  middle: number | null;
  high: number | null;
}

export type Reason = "subject" | "buyer" | "region" | "size" | "time" | "terms";

export interface Criterion {
  name: string;
  weight: number;
}

export interface Condition {
  kind: "register" | "licence" | "finance" | "experience" | "other";
  needed: boolean;
  text: string;
}

export interface FinishedTender {
  id: string;
  title: string;
  buyer: string;
  city: string | null;
  published: string;
  offers: number;
  winning: number | null;
  parts: number;
}

export interface OfferSummary {
  tenders: number;
  shares: number[];
  price_gap: number | null;
  prices: number[] | null;
}

export interface TenderDetails extends Tender {
  notice_id: string;
  number: string;
  buyer_id: number | null;
  eu_funded: boolean | null;
  deposit: boolean | null;
  security: boolean | null;
  conditions: Condition[] | null;
  criteria: Criterion[] | null;
  reasons: Record<Reason, number> | null;
  changed: string[] | null;
  region: number | null;
  averages: { everywhere: number | null; industry: number | null };
  all_parts: TenderPart[];
  similar: OfferSummary & { exact: boolean; finished: FinishedTender[] };
  buyer_history: { tenders: number; small: number | null; single: number | null };
}

export interface BuyerProfile {
  id: number;
  name: string;
  city: string | null;
  finished: number;
  cancelled: number | null;
  cancelled_everywhere: number | null;
  small_everywhere: number | null;
  offers: OfferSummary;
  industries: { industry: string; tenders: number; small: number; everywhere: number | null }[];
  recent: FinishedTender[];
  open: number;
  tenders: Tender[];
}

export interface Province {
  id: string;
  open: number;
  tenders: number;
  small: number | null;
}

export interface Range {
  start: number;
  tenders: number;
  expected: number;
  actual: number;
}

export interface Track {
  forecasts: number;
  since: string | null;
  checked: number;
  right: number;
  ranges: Range[];
  recent: {
    id: string;
    title: string;
    buyer: string;
    parts: number;
    part: number;
    chance: number;
    offers: number;
    published: string;
  }[];
}

export interface Scores {
  accuracy: number;
  confident_share: number;
  confident_and_right: number | null;
  ranges?: Range[];
}

export interface Report {
  tenders: number;
  finished: number;
  open: number;
  since: string | null;
  updated: string | null;
  quality: {
    tested_on: { from: string; to: string; tenders: number; levels: { small: number } };
    industry_average: Scores;
    model: Scores;
    sources?: Partial<
      Record<Source, { tenders: number; settled: number; small: number; model: Scores }>
    >;
    prices?: { tenders: number; shown: number; inside: number } | null;
  } | null;
}

export interface Filters {
  q: string;
  industry: string;
  province: string;
  kind: string;
  source: string;
  min_chance: string;
  sort: Sort;
  page: number;
}
