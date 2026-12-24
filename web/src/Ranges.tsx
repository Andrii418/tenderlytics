import { count, percent } from "./format";
import { t } from "./text";
import type { Range } from "./types";

const ENOUGH = 20;

function label({ start }: Range): string {
  const from = Math.round(start * 100);
  return `${from}–${from + 20}%`;
}

export function Ranges({ tested, live }: { tested: Range[]; live: Range[] }) {
  const checked = new Map(live.filter(({ tenders }) => tenders >= ENOUGH).map((range) => [range.start, range]));
  return (
    <table className="ranges">
      <caption>{t.trust}</caption>
      <thead>
        <tr>
          <th scope="col">{t.chanceByModel}</th>
          <th scope="col">{t.howOften}</th>
          <th scope="col">{t.results}</th>
          {checked.size > 0 && <th scope="col">{t.live}</th>}
        </tr>
      </thead>
      <tbody>
        {[...tested].reverse().map((range) => {
          const now = checked.get(range.start);
          return (
            <tr key={range.start}>
              <th scope="row">{label(range)}</th>
              <td>
                <span className="track-bar">
                  <span className="rail">
                    <span style={{ width: percent(range.actual) }} />
                  </span>
                  <b>{percent(range.actual)}</b>
                </span>
              </td>
              <td>{count(range.tenders)}</td>
              {checked.size > 0 && <td>{now ? percent(now.actual) : "–"}</td>}
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}
