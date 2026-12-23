import { count, day, percent } from "./format";
import type { Track as TrackRecord } from "./types";

const ENOUGH = 2000;

export function Track({ track, onOpen }: { track: TrackRecord; onOpen: (tender: string) => void }) {
  if (!track.forecasts) return null;
  return (
    <section className="track" id="sprawdzian">
      <h3>Sprawdzian na żywo</h3>
      <p>
        {track.since && `Od ${day(track.since)} zapisujemy`} każdą prognozę przed terminem składania ofert i już jej nie
        zmieniamy. Gdy pojawia się wynik przetargu, porównujemy go z prognozą.
      </p>
      {track.checked === 0 ? (
        <p>
          Przetargi czekające na wynik: {count(track.forecasts)}. Wyniki pojawiają się zwykle około miesiąca po terminie
          składania ofert.
        </p>
      ) : (
        <>
          <p className="score">
            <b>{percent(track.right / track.checked)}</b>
            <span>
              trafionych prognoz. Sprawdzone przetargi: {count(track.checked)} z {count(track.forecasts)}.
            </span>
          </p>
          {track.checked < ENOUGH && (
            <p>
              To wczesny wynik i może być zbyt dobry. Najszybciej kończą się przetargi, w których ofert jest mało.
            </p>
          )}
          <h4>Ostatnio sprawdzone</h4>
          <ul className="checked">
            {track.recent.map((item) => {
              const right = item.chance >= 0.5 === item.offers <= 2;
              return (
                <li key={`${item.id}-${item.part}`}>
                  <span className={right ? "right" : "wrong"}>{right ? "Trafiona" : "Nietrafiona"}</span>
                  <span>
                    <button type="button" className="link" onClick={() => onOpen(item.id)}>
                      {item.title}
                    </button>
                    <span>
                      Szansa na najwyżej 2 oferty: {percent(item.chance)}. Liczba ofert: {item.offers}
                      {item.parts > 1 && ` (część ${item.part})`}.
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
