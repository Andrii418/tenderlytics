import { useEffect, useState } from "react";
import { getMap } from "./api";
import { count, percent } from "./format";
import { MAP_SIZE, SHAPES } from "./shapes";
import type { Province } from "./types";

const COLORS = ["#cfe8dc", "#9fd0b9", "#63b18e", "#27855f", "#0a5638"];
const FIRST_DARK = 3;
const ENOUGH = 20;

interface Props {
  industry: string;
  industryName: string | undefined;
  selected: string;
  onSelect: (province: string) => void;
}

const whole = (share: number) => Math.round(share * 100);

function scale(shares: number[]): { start: number; step: number } {
  const start = Math.floor(Math.min(...shares) / 5) * 5;
  const width = Math.max(...shares) - start;
  return { start, step: Math.max(5, Math.ceil(width / COLORS.length / 5) * 5) };
}

export function MarketMap({ industry, industryName, selected, onSelect }: Props) {
  const [provinces, setProvinces] = useState<Province[] | null>(null);
  const [active, setActive] = useState("");

  useEffect(() => {
    const control = new AbortController();
    getMap(industry, control.signal).then(setProvinces, () => {
      if (!control.signal.aborted) setProvinces(null);
    });
    return () => control.abort();
  }, [industry]);

  if (!provinces) return null;
  const known = provinces.filter(({ small, tenders }) => small !== null && tenders >= ENOUGH);
  if (known.length === 0) return null;
  const { start, step } = scale(known.map(({ small }) => whole(small!)));
  const shade = (small: number) => Math.min(COLORS.length - 1, Math.floor((whole(small) - start) / step));
  const used = Math.max(...known.map(({ small }) => shade(small!))) + 1;
  const shown = provinces.find(({ id }) => id === (active || selected));
  const best = [...known].sort((a, b) => b.small! - a.small!).slice(0, 3);
  const ordered = [...provinces].sort((a, b) => Number(a.id === shown?.id) - Number(b.id === shown?.id));

  return (
    <aside className="map" id="mapa" aria-label="Mapa konkurencji">
      <h2>Gdzie jest najmniej rywali</h2>
      <p>
        {industryName ?? "Wszystkie branże"}. Odsetek zakończonych przetargów, w których wpłynęły najwyżej 2 oferty.
      </p>
      <svg viewBox={MAP_SIZE} role="group" aria-label="Województwa" onPointerLeave={() => setActive("")}>
        {ordered.map((province) => {
          const { id, name, small, tenders } = province;
          const enough = small !== null && tenders >= ENOUGH;
          const level = enough ? shade(small) : -1;
          const pick = () => onSelect(id === selected ? "" : id);
          return (
            <g
              key={id}
              role="button"
              tabIndex={0}
              aria-pressed={id === selected}
              aria-label={`${name}: ${enough ? percent(small) : "za mało danych"}`}
              className={id === shown?.id ? "shown" : ""}
              onClick={pick}
              onKeyDown={(event) => {
                if (event.key !== "Enter" && event.key !== " ") return;
                event.preventDefault();
                pick();
              }}
              onPointerEnter={() => setActive(id)}
              onFocus={() => setActive(id)}
              onBlur={() => setActive("")}
            >
              <path d={SHAPES[id].path} fill={enough ? COLORS[level] : "#e4e9e6"} />
              {enough && (
                <text x={SHAPES[id].x} y={SHAPES[id].y} className={level >= FIRST_DARK ? "light" : ""}>
                  {percent(small)}
                </text>
              )}
            </g>
          );
        })}
      </svg>
      <ol className="legend" aria-hidden="true">
        {COLORS.slice(0, used).map((color, number) => (
          <li key={color}>
            <span style={{ background: color }} />
            {start + number * step}–{Math.min(100, start + (number + 1) * step)}%
          </li>
        ))}
      </ol>
      <p className="picked">
        {shown ? (
          <>
            <b>{shown.name}</b>. Otwarte przetargi: {count(shown.open)}, zakończone: {count(shown.tenders)}.{" "}
            {shown.id === selected ? "Kliknij, żeby wrócić do całej Polski." : "Kliknij, żeby zobaczyć przetargi."}
          </>
        ) : (
          <>Najmniejsza konkurencja: {best.map(({ name, small }) => `${name} ${percent(small!)}`).join(", ")}.</>
        )}
      </p>
    </aside>
  );
}
