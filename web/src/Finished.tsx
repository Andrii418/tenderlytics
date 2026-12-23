import { OFFERS, amount, countOf, day } from "./format";
import type { FinishedTender } from "./types";

export function Finished({ tenders, showPlace }: { tenders: FinishedTender[]; showPlace: boolean }) {
  return (
    <ul className="finished">
      {tenders.map((item) => (
        <li key={item.id}>
          <strong>{item.title}</strong>
          <span>
            {showPlace && `${item.city ?? item.buyer}, `}
            {day(item.published)}
          </span>
          <span>
            {countOf(item.offers, OFFERS)}
            {item.winning !== null && `, wygrana: ${amount(item.winning)}`}
            {item.parts > 1 && " (część 1)"}
          </span>
        </li>
      ))}
    </ul>
  );
}
