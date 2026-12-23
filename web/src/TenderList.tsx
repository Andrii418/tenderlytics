import { PARTS, countOf, moment, percent, timeLeft } from "./format";
import type { Tender } from "./types";

interface Props {
  tenders: Tender[];
  industries: Map<string, string>;
  selected: string | null;
  onOpen: (id: string) => void;
}

export function TenderList({ tenders, industries, selected, onOpen }: Props) {
  return (
    <ul className="list">
      {tenders.map((tender) => (
        <li key={tender.id}>
          <button
            type="button"
            aria-current={tender.id === selected || undefined}
            onClick={() => onOpen(tender.id)}
          >
            <Chance value={tender.chance ?? 0} />
            <span className="about">
              <strong>{tender.title}</strong>
              <span>
                {tender.buyer}
                {tender.city && `, ${tender.city}`}
              </span>
              <span className="facts">
                {tender.industry && <span>{industries.get(tender.industry) ?? "Inna branża"}</span>}
                {tender.parts > 1 && <span>{countOf(tender.parts, PARTS)}</span>}
                {tender.deadline && (
                  <span title={moment(tender.deadline)}>{timeLeft(tender.deadline)}</span>
                )}
              </span>
            </span>
          </button>
        </li>
      ))}
    </ul>
  );
}

function Chance({ value }: { value: number }) {
  return (
    <span className="chance">
      <span className="hidden">Szansa na małą konkurencję: </span>
      <b>{percent(value)}</b>
      <span className="meter" aria-hidden="true">
        <span style={{ width: percent(value) }} />
      </span>
    </span>
  );
}
