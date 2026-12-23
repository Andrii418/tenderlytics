export type Kind = "Works" | "Delivery" | "Services";
export type Sort = "chance" | "deadline" | "newest";

export interface Option {
  id: string;
  name: string;
  tenders?: number;
}

export interface FilterOptions {
  industries: Option[];
  provinces: Option[];
  kinds: Option[];
}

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
  parts: number;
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
  chance: number | null;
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

export interface TenderDetails extends Tender {
  notice_id: string;
  number: string;
  eu_funded: boolean | null;
  deposit: boolean | null;
  security: boolean | null;
  all_parts: TenderPart[];
  similar: {
    tenders: number;
    shares: number[];
    price_gap: number | null;
    prices: number[] | null;
    exact: boolean;
    finished: FinishedTender[];
  };
  buyer_history: { tenders: number; small: number | null; single: number | null };
}

export interface Scores {
  accuracy: number;
  confident_share: number;
  confident_and_right: number | null;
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
  } | null;
}

export interface Filters {
  q: string;
  industry: string;
  province: string;
  kind: string;
  min_chance: string;
  sort: Sort;
  page: number;
}
