import type { FilterOptions, Filters, Option, Sort } from "./types";

const CHANCES = [
  { value: "", label: "Wszystkie" },
  { value: "0.6", label: "od 60%" },
  { value: "0.8", label: "od 80%" },
];

interface Props {
  filters: Filters;
  options: FilterOptions | null;
  onChange: (change: Partial<Filters>) => void;
}

export function FilterBar({ filters, options, onChange }: Props) {
  return (
    <form className="filters" role="search" onSubmit={(event) => event.preventDefault()}>
      <label className="search">
        Szukaj
        <input
          type="search"
          value={filters.q}
          maxLength={100}
          placeholder="np. sprzątanie, szkoła, Tarnów"
          onChange={(event) => onChange({ q: event.target.value })}
        />
      </label>
      <Choice label="Branża" all="Wszystkie branże" value={filters.industry} options={options?.industries} onChange={(industry) => onChange({ industry })} />
      <Choice label="Województwo" all="Cała Polska" value={filters.province} options={options?.provinces} onChange={(province) => onChange({ province })} />
      <Choice label="Rodzaj" all="Każdy rodzaj" value={filters.kind} options={options?.kinds} onChange={(kind) => onChange({ kind })} />
      <fieldset>
        <legend>Szansa na małą konkurencję</legend>
        <div className="switch">
          {CHANCES.map(({ value, label }) => (
            <label key={value}>
              <input
                type="radio"
                name="chance"
                checked={filters.min_chance === value}
                onChange={() => onChange({ min_chance: value })}
              />
              <span>{label}</span>
            </label>
          ))}
        </div>
      </fieldset>
      <label>
        Kolejność
        <select value={filters.sort} onChange={(event) => onChange({ sort: event.target.value as Sort })}>
          <option value="newest">Najnowsze</option>
          <option value="deadline">Najbliższy termin</option>
          <option value="chance">Największa szansa</option>
        </select>
      </label>
    </form>
  );
}

interface ChoiceProps {
  label: string;
  all: string;
  value: string;
  options: Option[] | undefined;
  onChange: (value: string) => void;
}

function Choice({ label, all, value, options = [], onChange }: ChoiceProps) {
  return (
    <label>
      {label}
      <select value={value} onChange={(event) => onChange(event.target.value)}>
        <option value="">{all}</option>
        {options.map(({ id, name, tenders }) => (
          <option key={id} value={id}>
            {tenders === undefined ? name : `${name} (${tenders})`}
          </option>
        ))}
      </select>
    </label>
  );
}
