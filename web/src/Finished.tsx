import { amount, countOf, day } from "./format";
import { t } from "./text";
import type { FinishedTender } from "./types";

export function Finished({ tenders, showPlace }: { tenders: FinishedTender[]; showPlace: boolean }) {
  return (
    <ul className="finished">
      {tenders.map((item) => (
        <li key={item.id}>
          <strong lang="pl">{item.title}</strong>
          <span>
            {showPlace && `${item.city ?? item.buyer}, `}
            {day(item.published)}
          </span>
          <span>
            {countOf(item.offers, t.offers)}
            {item.winning !== null && `, ${t.winning(amount(item.winning))}`}
            {item.parts > 1 && ` ${t.firstPart}`}
          </span>
        </li>
      ))}
    </ul>
  );
}
