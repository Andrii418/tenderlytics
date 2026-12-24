import { amount, percent, period } from "./format";
import { t } from "./text";
import type { Criterion, TenderDetails, TenderPart } from "./types";

const yesNo = (value: boolean | null) => (value === null ? t.noInformation : value ? t.yes : t.no);

function range(
  parts: TenderPart[],
  read: (part: TenderPart) => number | null,
  write: (value: number) => string,
  between: (low: string, high: string) => string,
): string | null {
  const values = parts.flatMap((part) => read(part) ?? []);
  if (values.length === 0) return null;
  const [low, high] = [Math.min(...values), Math.max(...values)];
  return low === high ? write(low) : between(write(low), write(high));
}

function byName(criteria: Criterion[]): [string, number][] {
  const weights = new Map<string, number>();
  for (const { name, weight } of criteria) {
    const shown = t.criteriaNames[name.toLowerCase()] ?? name;
    weights.set(shown, (weights.get(shown) ?? 0) + weight);
  }
  return [...weights];
}

export function Terms({ tender }: { tender: TenderDetails }) {
  const { all_parts: parts, criteria, conditions } = tender;
  const deposit = tender.deposit === false ? null : range(parts, (part) => part.deposit, amount, t.depositRange);
  const duration = range(parts, (part) => part.duration, period, t.durationRange);
  return (
    <section>
      <h3>{t.terms}</h3>
      <dl className="summary">
        <div>
          <dt>{t.deposit}</dt>
          <dd>{deposit ?? yesNo(tender.deposit)}</dd>
        </div>
        <div>
          <dt>{t.security}</dt>
          <dd>{yesNo(tender.security)}</dd>
        </div>
        {duration && (
          <div>
            <dt>{t.duration}</dt>
            <dd>{duration}</dd>
          </div>
        )}
      </dl>

      {criteria && criteria.length > 0 && (
        <>
          <h4>{t.criteria}</h4>
          <ul className="criteria">
            {byName(criteria).map(([name, weight]) => (
              <li key={name}>
                <b>{percent(weight / 100)}</b>
                <span>{name}</span>
              </li>
            ))}
          </ul>
        </>
      )}

      {conditions && conditions.length > 0 && (
        <>
          <h4>{t.requirements}</h4>
          <ul className="conditions">
            {conditions.map(({ kind, needed, text }) => (
              <li key={kind}>
                {needed ? (
                  <details>
                    <summary>{t.conditions[kind]}</summary>
                    <p lang="pl">{text}</p>
                  </details>
                ) : (
                  <p>
                    {t.conditions[kind]}: <span>{t.notRequired}</span>
                  </p>
                )}
              </li>
            ))}
          </ul>
        </>
      )}
      <p className="note">{t.termsNote}</p>
    </section>
  );
}
