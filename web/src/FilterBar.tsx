import { language, t } from "./text";
import type { FilterOptions, Filters, Option, Sort } from "./types";

interface Props {
  filters: Filters;
  options: FilterOptions | null;
  company: boolean;
  onChange: (change: Partial<Filters>) => void;
}

export function FilterBar({ filters, options, company, onChange }: Props) {
  const chances = [
    { value: "", label: t.everyChance },
    { value: "0.6", label: t.chanceFrom("60%") },
    { value: "0.8", label: t.chanceFrom("80%") },
  ];
  return (
    <form
      className={company ? "filters fewer" : "filters"}
      role="search"
      onSubmit={(event) => event.preventDefault()}
    >
      {!company && (
        <label className="search">
          {t.search}
          <input
            type="search"
            value={filters.q}
            maxLength={100}
            placeholder={t.searchHint}
            onChange={(event) => onChange({ q: event.target.value })}
          />
        </label>
      )}
      <Choice
        label={t.industry}
        all={t.everyIndustry}
        value={filters.industry}
        options={options?.industries}
        onChange={(industry) => onChange({ industry })}
      />
      <Choice
        label={t.province}
        all={t.country}
        value={filters.province}
        options={options?.provinces}
        onChange={(province) => onChange({ province })}
      />
      <Choice
        label={t.kind}
        all={t.everyKind}
        value={filters.kind}
        options={options?.kinds}
        onChange={(kind) => onChange({ kind })}
      />
      <Choice
        label={t.source}
        all={t.everySource}
        value={filters.source}
        options={options?.sources}
        onChange={(source) => onChange({ source })}
      />
      <fieldset>
        <legend>{t.lowCompetition}</legend>
        <div className="switch">
          {chances.map(({ value, label }) => (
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
      {!company && (
        <label>
          {t.order}
          <select value={filters.sort} onChange={(event) => onChange({ sort: event.target.value as Sort })}>
            <option value="newest">{t.newest}</option>
            <option value="deadline">{t.soonest}</option>
            <option value="chance">{t.bestChance}</option>
          </select>
        </label>
      )}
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
  const shown = options
    .filter(({ id, tenders }) => tenders !== 0 || id === value)
    .sort((a, b) => a.name[language].localeCompare(b.name[language], t.locale));
  return (
    <label>
      {label}
      <select value={value} onChange={(event) => onChange(event.target.value)}>
        <option value="">{all}</option>
        {shown.map(({ id, name, tenders }) => (
          <option key={id} value={id}>
            {tenders === undefined ? name[language] : `${name[language]} (${tenders})`}
          </option>
        ))}
      </select>
    </label>
  );
}
