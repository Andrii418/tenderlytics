import { percent } from "./format";
import { t } from "./text";

const LABELS = ["0", "1", "2", "3", "4", "5", "6+"];
const SMALL = 3;

export function OffersChart({ shares, of }: { shares: number[]; of: string }) {
  const highest = Math.max(...shares, 0.01);
  const small = shares.slice(0, SMALL).reduce((sum, share) => sum + share, 0);
  return (
    <figure className="chart">
      <figcaption>
        <span className="key" /> {t.chartSmall} <b>{percent(small)}</b> {of}
      </figcaption>
      <ol>
        {shares.map((share, offers) => (
          <li key={LABELS[offers]} className={offers < SMALL ? "small" : ""} tabIndex={0}>
            <span className="tip">{percent(share)}</span>
            <span className="bar" style={{ height: `${(share / highest) * 100}%` }} />
            <span className="tick">
              {LABELS[offers]}
              <span className="hidden">{t.chartValue(percent(share))}</span>
            </span>
          </li>
        ))}
      </ol>
      <p aria-hidden="true">{t.chartOffers}</p>
    </figure>
  );
}
