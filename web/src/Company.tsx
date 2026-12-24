import { useEffect, useMemo, useState } from "react";
import { getChosen, getMatches, getWords } from "./api";
import { countOf } from "./format";
import { type Known, prepare, rank } from "./match";
import { Failed } from "./Search";
import { type ListProps, TenderList } from "./TenderList";
import { t } from "./text";
import type { Filters, Match, Tender, Words } from "./types";

const PAGE = 20;

const allowedBy = (filters: Filters) => (tender: Match) =>
  (!filters.industry || tender.cpv.startsWith(filters.industry)) &&
  (!filters.province || tender.province === filters.province) &&
  (!filters.kind || tender.kind === filters.kind) &&
  (!filters.source || tender.source === filters.source) &&
  tender.chance >= Number(filters.min_chance);

export function Company({ text, filters, ...list }: ListProps & { text: string; filters: Filters }) {
  const [description, setDescription] = useState(text.trim());
  const [data, setData] = useState<{ words: Words; tenders: Known[] } | null>(null);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const [shown, setShown] = useState(PAGE);
  const [tenders, setTenders] = useState<Tender[]>([]);

  useEffect(() => {
    setFailed(false);
    Promise.all([getWords(), getMatches()]).then(
      ([words, matches]) => setData({ words, tenders: prepare(matches) }),
      () => setFailed(true),
    );
  }, [attempt]);

  useEffect(() => {
    const timer = setTimeout(() => {
      setDescription(text.trim());
      setShown(PAGE);
    }, 300);
    return () => clearTimeout(timer);
  }, [text]);

  const query = JSON.stringify(filters);
  const ranking = useMemo(
    () => (data && description ? rank(description, data.words, data.tenders, allowedBy(JSON.parse(query))) : null),
    [data, description, query],
  );
  const ids = JSON.stringify(ranking?.found.slice(0, shown).map(({ id }) => id) ?? []);

  useEffect(() => {
    const wanted: string[] = JSON.parse(ids);
    if (wanted.length === 0) {
      setTenders([]);
      return;
    }
    const control = new AbortController();
    getChosen(wanted, control.signal).then(setTenders, () => {
      if (!control.signal.aborted) setFailed(true);
    });
    return () => control.abort();
  }, [ids]);

  const notes = new Map(
    ranking?.found.slice(0, shown).map(({ id, words }) => [id, t.matches(words.join(", "))]) ?? [],
  );

  return (
    <>
      {failed ? (
        <Failed onRetry={() => setAttempt(attempt + 1)} />
      ) : !description ? (
        <p className="message">{t.companyEmpty}</p>
      ) : !ranking ? (
        <p className="message" role="status">
          {t.loading}
        </p>
      ) : (
        <>
          <div className="understood" role="status">
            <p>{ranking.found.length > 0 ? t.matching(countOf(ranking.found.length, t.tenders)) : t.noMatches}</p>
            {ranking.places.length > 0 && (
              <p>{t.where(ranking.places.map((place) => list.names.provinces.get(place) ?? place).join(", "))}</p>
            )}
            {ranking.unknown.length > 0 && <p>{t.unknownWords(ranking.unknown.join(", "))}</p>}
          </div>
          {ranking.found.length > 0 && <TenderList tenders={tenders} notes={notes} {...list} />}
          {ranking.found.length > shown && shown < 100 && (
            <div className="pages">
              <button type="button" onClick={() => setShown(shown + PAGE)}>
                {t.more}
              </button>
            </div>
          )}
        </>
      )}
    </>
  );
}
