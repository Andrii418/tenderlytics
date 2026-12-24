import { countOf, moment, percent, timeLeft } from "./format";
import { Star } from "./Star";
import { t } from "./text";
import type { Names, Tender } from "./types";
import type { Saved } from "./useSaved";

export interface ListProps {
  names: Names;
  selected: string | null;
  saved: Saved;
  onOpen: (id: string) => void;
  onSave: (tender: Tender) => void;
}

interface Props extends ListProps {
  tenders: Tender[];
  notes?: Map<string, string>;
}

export function TenderList({ tenders, names, selected, saved, notes, onOpen, onSave }: Props) {
  return (
    <ul className="list">
      {tenders.map((tender) => (
        <li key={tender.id}>
          <button
            type="button"
            className="tender"
            aria-current={tender.id === selected || undefined}
            onClick={() => onOpen(tender.id)}
          >
            <Chance value={tender.chance} />
            <span className="about">
              <strong>{tender.title}</strong>
              <span>
                {tender.buyer}
                {tender.city && `, ${tender.city}`}
              </span>
              <span className="facts">
                {tender.industry && <span>{names.industries.get(tender.industry) ?? t.otherIndustry}</span>}
                {tender.source === "TED" && <span>{t.european}</span>}
                {tender.parts > 1 && <span>{countOf(tender.parts, t.parts)}</span>}
                {tender.deadline && (
                  <b title={moment(tender.deadline)}>
                    {timeLeft(tender.deadline)}
                    {tender.first_deadline && !notes?.has(tender.id) && ` (${t.movedDeadline})`}
                  </b>
                )}
              </span>
              {notes?.has(tender.id) && <span className="why">{notes.get(tender.id)}</span>}
            </span>
          </button>
          <Star on={saved[tender.id] !== undefined} onClick={() => onSave(tender)} />
        </li>
      ))}
    </ul>
  );
}

function Chance({ value }: { value: number | null }) {
  return (
    <span className="chance">
      <span className="hidden">{t.lowCompetition}: </span>
      <b>{value === null ? "–" : percent(value)}</b>
      <span className="meter" aria-hidden="true">
        <span style={{ width: percent(value ?? 0) }} />
      </span>
    </span>
  );
}
