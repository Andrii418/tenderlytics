import { count, day, percent } from "./format";
import { t } from "./text";
import type { Track as TrackRecord } from "./types";

const ENOUGH = 2000;

export function Track({ track, onOpen }: { track: TrackRecord; onOpen: (tender: string) => void }) {
  if (!track.forecasts || !track.since) return null;
  return (
    <section className="track" id="sprawdzian">
      <h3>{t.liveTest}</h3>
      <p>{t.liveIntro(day(track.since))}</p>
      {track.checked === 0 ? (
        <p>{t.liveWaiting(count(track.forecasts))}</p>
      ) : (
        <>
          <p className="score">
            <b>{percent(track.right / track.checked)}</b>
            <span>{t.liveScore(count(track.checked), count(track.forecasts))}</span>
          </p>
          {track.checked < ENOUGH && <p>{t.liveEarly}</p>}
          <h4>{t.liveRecent}</h4>
          <ul className="checked">
            {track.recent.map((item) => {
              const right = item.chance >= 0.5 === item.offers <= 2;
              return (
                <li key={`${item.id}-${item.part}`}>
                  <span className={right ? "right" : "wrong"}>{right ? t.hit : t.miss}</span>
                  <span>
                    <button type="button" className="link" onClick={() => onOpen(item.id)}>
                      {item.title}
                    </button>
                    <span>
                      {t.liveItem(percent(item.chance), count(item.offers))}
                      {item.parts > 1 && ` (${t.part(String(item.part)).toLowerCase()})`}.
                    </span>
                  </span>
                </li>
              );
            })}
          </ul>
        </>
      )}
    </section>
  );
}
