import { useCallback, useEffect, useMemo, useState } from "react";
import { flushSync } from "react-dom";
import { getFilterOptions, getReport, getTrack } from "./api";
import { Buyer } from "./Buyer";
import { Company } from "./Company";
import { CompanyField } from "./CompanyField";
import { Details } from "./Details";
import { FilterBar } from "./FilterBar";
import { countOf } from "./format";
import { MarketMap } from "./MarketMap";
import { Quality } from "./Quality";
import { SavedList } from "./SavedList";
import { Search } from "./Search";
import { language, t } from "./text";
import type { FilterOptions, Names, Option, Report, Track, View } from "./types";
import { useAddress } from "./useAddress";
import { useCompany } from "./useCompany";
import { useSaved } from "./useSaved";

const namesOf = (options: Option[] = []) => new Map(options.map(({ id, name }) => [id, name[language]]));

export function App({ onLanguage }: { onLanguage: () => void }) {
  const { view, filters, tender, buyer, filter, open, openBuyer, show } = useAddress();
  const { saved, toggle } = useSaved();
  const [company, setCompany] = useCompany();
  const [options, setOptions] = useState<FilterOptions | null>(null);
  const [report, setReport] = useState<Report | null>(null);
  const [track, setTrack] = useState<Track | null>(null);

  useEffect(() => {
    getFilterOptions().then(setOptions, () => setOptions(null));
    getReport().then(setReport, () => setReport(null));
    getTrack().then(setTrack, () => setTrack(null));
  }, []);

  const names: Names = useMemo(
    () => ({
      industries: namesOf(options?.industries),
      provinces: namesOf(options?.provinces),
      kinds: namesOf(options?.kinds),
    }),
    [options],
  );
  const closeBuyer = useCallback(() => openBuyer(null), [openBuyer]);
  const closeTender = useCallback(() => open(null), [open]);

  const size = Object.keys(saved).length;
  const views: [View, string][] = [
    ["all", t.viewAll],
    ["company", t.viewCompany],
    ["saved", size > 0 ? `${t.viewSaved} (${size})` : t.viewSaved],
  ];
  const list = { names, selected: tender, saved, onOpen: open, onSave: toggle };

  return (
    <>
      <header className="top">
        <a className="brand" href="/">
          <img src="/icon.svg" alt="" width="28" height="28" />
          Tenderlytics
        </a>
        <nav aria-label={t.onThisPage}>
          <a href="#mapa" onClick={() => (tender || buyer) && flushSync(closeTender)}>
            {t.mapLink}
          </a>
          <a href="#prognoza">{t.forecastLink}</a>
          <button type="button" lang={language === "pl" ? "en" : "pl"} onClick={onLanguage}>
            {t.otherLanguage}
          </button>
        </nav>
      </header>

      <main>
        <section className="intro">
          <h1>{t.heading}</h1>
          <p>{t.intro(report ? countOf(report.open, t.openTenders) : t.someOpenTenders)}</p>
        </section>

        <nav className="views" aria-label={t.views}>
          {views.map(([id, name]) => (
            <button key={id} type="button" aria-current={id === view || undefined} onClick={() => show(id)}>
              {name}
            </button>
          ))}
        </nav>

        {view === "company" && <CompanyField text={company} onChange={setCompany} />}
        {view !== "saved" && (
          <FilterBar filters={filters} options={options} company={view === "company"} onChange={filter} />
        )}

        <div className="columns" id="results">
          <section className="results" aria-label={t.results}>
            {view === "company" ? (
              <Company text={company} filters={filters} {...list} />
            ) : view === "saved" ? (
              <SavedList {...list} />
            ) : (
              <Search filters={filters} onFilter={filter} {...list} />
            )}
          </section>

          {buyer ? (
            <Buyer key={buyer} id={buyer} tender={tender} names={names} onOpen={open} onClose={closeBuyer} />
          ) : tender ? (
            <Details
              key={tender}
              id={tender}
              names={names}
              saved={saved}
              tested={report?.quality?.prices ?? null}
              onSave={toggle}
              onBuyer={openBuyer}
              onClose={closeTender}
            />
          ) : (
            <MarketMap
              industry={filters.industry}
              names={names}
              selected={filters.province}
              onSelect={(province) => filter({ province })}
            />
          )}
        </div>

        <Quality report={report} track={track} onOpen={open} />
      </main>

      <footer>{t.footer}</footer>
    </>
  );
}
