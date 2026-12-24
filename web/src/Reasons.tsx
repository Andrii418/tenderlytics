import { amount, count, countOf, daysBetween, percent } from "./format";
import { t } from "./text";
import type { Names, Reason, TenderDetails } from "./types";

const VISIBLE = 0.01;
const SMALLEST_SCALE = 0.1;

interface Props {
  tender: TenderDetails;
  names: Names;
}

function explains(change: number, share: number, average: number): boolean {
  const difference = Math.round(share * 100) - Math.round(average * 100);
  return Math.sign(difference) === Math.sign(change);
}

function fact(reason: Reason, change: number, { tender, names }: Props): string | null {
  const { similar, buyer_history: buyer, all_parts: parts, averages, region, province } = tender;
  const everywhere = averages.everywhere ?? 0;
  if (reason === "subject" && similar.tenders > 0) {
    const share = similar.shares[0] + similar.shares[1] + similar.shares[2];
    return explains(change, share, everywhere)
      ? t.subjectFact(percent(share), percent(everywhere))
      : t.subjectText;
  }
  if (reason === "buyer") {
    if (buyer.tenders === 0 || buyer.small === null) return t.buyerUnknown;
    return explains(change, buyer.small, everywhere)
      ? t.buyerFact(percent(buyer.small), countOf(buyer.tenders, t.tenders), percent(everywhere))
      : t.buyerType;
  }
  if (reason === "region" && region !== null && province && averages.industry !== null) {
    return explains(change, region, averages.industry)
      ? t.regionFact(names.provinces.get(province) ?? province, percent(region), percent(averages.industry))
      : null;
  }
  if (reason === "size") {
    const deposits = parts.flatMap(({ deposit }) => deposit ?? []);
    if (parts.length > 1) return t.partsFact(countOf(parts.length, t.parts));
    return deposits.length > 0 ? t.depositFact(amount(deposits[0])) : null;
  }
  const deadline = tender.first_deadline ?? tender.deadline;
  if (reason === "time" && deadline) {
    return t.timeFact(countOf(Math.max(0, daysBetween(tender.published, deadline)), t.days));
  }
  const weight = parts[0]?.price_weight;
  return reason === "terms" && weight ? t.priceFact(percent(weight / 100)) : null;
}

export function Reasons({ tender, names }: Props) {
  const reasons = Object.entries(tender.reasons ?? {}) as [Reason, number][];
  const shown = reasons
    .filter(([, change]) => Math.abs(change) >= VISIBLE)
    .sort(([, a], [, b]) => Math.abs(b) - Math.abs(a));
  if (shown.length === 0) return null;
  const full = Math.max(SMALLEST_SCALE, Math.abs(shown[0][1]));
  return (
    <>
      <p>{t.whyHelp}</p>
      <ul className="reasons">
        {shown.map(([reason, change]) => {
          const points = Math.round(change * 100);
          const up = change > 0;
          const text = fact(reason, change, { tender, names });
          return (
            <li key={reason} className={up ? "up" : "down"}>
              <span className="scale" aria-hidden="true">
                <span style={{ width: `${(Math.abs(change) / full) * 50}%` }} />
              </span>
              <b>{`${up ? "+" : "−"}${count(Math.abs(points))}`}</b>
              <span>
                <strong>{t.reasons[reason]}</strong>
                {text && <span>{text}</span>}
              </span>
            </li>
          );
        })}
      </ul>
    </>
  );
}
