import { percent } from "./format";

const LABELS = ["0", "1", "2", "3", "4", "5", "6+"];
const SMALL = 3;

export function OffersChart({ shares }: { shares: number[] }) {
  const highest = Math.max(...shares, 0.01);
  const small = shares.slice(0, SMALL).reduce((sum, share) => sum + share, 0);
  return (
    <figure className="chart">
      <figcaption>
        <span className="key" /> 0–2 oferty: <b>{percent(small)}</b> podobnych przetargów
      </figcaption>
      <ol>
        {shares.map((share, offers) => (
          <li key={LABELS[offers]} className={offers < SMALL ? "small" : ""} tabIndex={0}>
            <span className="tip">{percent(share)}</span>
            <span className="bar" style={{ height: `${(share / highest) * 100}%` }} />
            <span className="tick">
              {LABELS[offers]}
              <span className="hidden"> ofert: {percent(share)}</span>
            </span>
          </li>
        ))}
      </ol>
      <p aria-hidden="true">liczba ofert</p>
    </figure>
  );
}
