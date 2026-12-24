import type { Match, Words } from "./types";

const PLAIN: Record<string, string> = { ą: "a", ć: "c", ę: "e", ł: "l", ń: "n", ó: "o", ś: "s", ź: "z", ż: "z" };
const ENDINGS =
  /(?:iego|iemu|ymi|imi|ego|emu|ach|ami|ych|ich|iej|iem|owi|om|ow|ej|em|ym|im|[aeiouy])$/;
const LONGEST = 7;
const SHORTEST = 3;
const SHORTEST_CORE = 4;
const CATEGORY = 4;
const CATEGORY_WEIGHT = 3;
const CERTAIN = 0.3;
const ELSEWHERE = 0.35;
const CHANCE_WEIGHT = 0.3;
const WORST_SHARE = 0.3;
const WORST_SCORE = 0.08;

const PLACES: [start: string, province: string][] = [
  ["dolnoslask", "PL02"],
  ["kujaw", "PL04"],
  ["lubelsk", "PL06"],
  ["lubelszcz", "PL06"],
  ["lubusk", "PL08"],
  ["lodzk", "PL10"],
  ["malopol", "PL12"],
  ["mazow", "PL14"],
  ["opolsk", "PL16"],
  ["opolszcz", "PL16"],
  ["podkarpac", "PL18"],
  ["podlas", "PL20"],
  ["zachodniopomor", "PL32"],
  ["pomorsk", "PL22"],
  ["pomorz", "PL22"],
  ["slask", "PL24"],
  ["swietokrzys", "PL26"],
  ["warmi", "PL28"],
  ["mazur", "PL28"],
  ["wielkopol", "PL30"],
];

export interface Known extends Match {
  stems: Set<string>;
}

export interface Ranked {
  id: string;
  words: string[];
}

export interface Ranking {
  found: Ranked[];
  unknown: string[];
  places: string[];
}

export type Allowed = (tender: Match) => boolean;

const plain = (text: string) => text.toLowerCase().replace(/[ąćęłńóśźż]/g, (letter) => PLAIN[letter]);
const split = (text: string) => text.match(/\p{L}{3,}/gu) ?? [];

export function stem(word: string): string {
  const simple = plain(word);
  let short = simple;
  for (let round = 0; round < 2; round += 1) {
    const core = short.replace(ENDINGS, "");
    if (core.length < SHORTEST_CORE) break;
    short = core;
  }
  short = short.slice(0, LONGEST);
  while (short.length > SHORTEST && /[aeiouy]$/.test(short)) short = short.slice(0, -1);
  return short.length >= SHORTEST ? short : simple;
}

export const prepare = (tenders: Match[]): Known[] =>
  tenders.map((tender) => ({ ...tender, stems: new Set(split(`${tender.title} ${tender.city ?? ""}`).map(stem)) }));

function readDescription(description: string) {
  const text = plain(description)
    .replace(/doln\w* slask\w*/g, "dolnoslaskie")
    .replace(/kujaw\w*[\s-]+pomor\w*/g, "kujawskie")
    .replace(/zachodni\w*[\s-]+pomor\w*/g, "zachodniopomorskie")
    .replace(/warmi\w*[\s-]+mazur\w*/g, "warminskie");
  const places = new Set<string>();
  const words = new Map<string, string>();
  for (const word of split(text)) {
    const place = PLACES.find(([start]) => word.startsWith(start));
    if (place) places.add(place[1]);
    else words.set(stem(word), word);
  }
  for (const word of split(description)) if (words.has(stem(word))) words.set(stem(word), word.toLowerCase());
  return { words, places };
}

export function rank(description: string, vocabulary: Words, tenders: Known[], allowed: Allowed): Ranking {
  const { words, places } = readDescription(description);
  const cities = new Set(tenders.flatMap(({ city }) => split(city ?? "").map(stem)));
  const rarest = Math.max(...Object.values(vocabulary).map(([rarity]) => rarity));
  const known = [...words].flatMap(([key, word]) => {
    const [rarity, categories] = vocabulary[key] ?? [cities.has(key) ? rarest : 0, {}];
    return rarity > 0 ? [{ key, word, rarity, categories }] : [];
  });
  const unknown = [...words].filter(([key]) => !vocabulary[key] && !cities.has(key)).map(([, word]) => word);
  const total = known.reduce((sum, { rarity }) => sum + rarity, 0);
  if (total === 0) return { found: [], unknown, places: [...places] };

  const scored = tenders.filter(allowed).map((tender) => {
    const category = tender.cpv.slice(0, CATEGORY);
    let score = 0;
    const matched: string[] = [];
    for (const { key, word, rarity, categories } of known) {
      const written = tender.stems.has(key) ? 1 : 0;
      const related = categories[category] ?? 0;
      score += rarity * (written + CATEGORY_WEIGHT * related);
      if (written || related >= CERTAIN) matched.push(word);
    }
    score /= total * (1 + CATEGORY_WEIGHT);
    const near = places.size === 0 || places.has(tender.province ?? "") ? 1 : ELSEWHERE;
    const order = score * near * (1 - CHANCE_WEIGHT + CHANCE_WEIGHT * tender.chance);
    return { id: tender.id, words: matched, score, order };
  });
  const best = scored.reduce((highest, { score }) => Math.max(highest, score), 0);
  const found = scored
    .filter(({ score }) => score >= Math.max(WORST_SCORE, best * WORST_SHARE))
    .sort((a, b) => b.order - a.order);
  return { found, unknown, places: [...places] };
}
