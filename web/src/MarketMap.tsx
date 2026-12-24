import { useEffect, useState } from "react";
import { getMap } from "./api";
import { count, percent } from "./format";
import { MAP_SIZE, SHAPES } from "./shapes";
import { t } from "./text";
import type { Names, Province } from "./types";

const COLORS = ["#cfe8dc", "#9fd0b9", "#63b18e", "#27855f", "#0a5638"];
const FIRST_DARK = 3;
const ENOUGH = 20;

interface Props {
  industry: string;
  names: Names;
  selected: string;
  onSelect: (province: string) => void;
}

const whole = (share: number) => Math.round(share * 100);

function scale(shares: number[]): { start: number; step: number } {
  const start = Math.floor(Math.min(...shares) / 5) * 5;
  const width = Math.max(...shares) - start;
  return { start, step: Math.max(5, Math.ceil(width / COLORS.length / 5) * 5) };
}

export function MarketMap({ industry, names, selected, onSelect }: Props) {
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
  const nameOf = (id: string) => names.provinces.get(id) ?? id;
  const known = provinces.filter(({ small, tenders }) => small !== null && tenders >= ENOUGH);
  if (known.length === 0) return null;
  const { start, step } = scale(known.map(({ small }) => whole(small!)));
  const shade = (small: number) => Math.min(COLORS.length - 1, Math.floor((whole(small) - start) / step));
  const used = Math.max(...known.map(({ small }) => shade(small!))) + 1;
  const shown = provinces.find(({ id }) => id === (active || selected));
  const best = [...known].sort((a, b) => b.small! - a.small!).slice(0, 3);
  const ordered = [...provinces].sort((a, b) => Number(a.id === shown?.id) - Number(b.id === shown?.id));

  return (
    <aside className="map" id="mapa" aria-label={t.mapLabel}>
      <h2>{t.mapHeading}</h2>
      <p>
        {names.industries.get(industry) ?? t.everyIndustry}. {t.mapHelp}
      </p>
      <svg viewBox={MAP_SIZE} role="group" aria-label={t.provinces} onPointerLeave={() => setActive("")}>
        {ordered.map((province) => {
          const { id, small, tenders } = province;
          const enough = small !== null && tenders >= ENOUGH;
          const level = enough ? shade(small) : -1;
          const pick = () => onSelect(id === selected ? "" : id);
          return (
            <g
              key={id}
              role="button"
              tabIndex={0}
              aria-pressed={id === selected}
              aria-label={`${nameOf(id)}: ${enough ? percent(small) : t.tooLittleData}`}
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
            <b>{nameOf(shown.id)}</b>. {t.mapPicked(count(shown.open), count(shown.tenders))}{" "}
            {shown.id === selected ? t.mapBack : t.mapOpen}
          </>
        ) : (
          t.mapBest(best.map(({ id, small }) => `${nameOf(id)} ${percent(small!)}`).join(", "))
        )}
      </p>
    </aside>
  );
}
