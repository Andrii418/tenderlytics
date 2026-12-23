import { useCallback, useEffect, useState } from "react";
import { flushSync } from "react-dom";
import { ApiError, getFilterOptions, getReport, getTenders, getTrack } from "./api";
import { Buyer } from "./Buyer";
import { Details } from "./Details";
import { Feed } from "./Feed";
import { FilterBar } from "./FilterBar";
import { TENDERS, count, countOf } from "./format";
import { MarketMap } from "./MarketMap";
import { Quality } from "./Quality";
import { TenderList } from "./TenderList";
import type { FilterOptions, Report, TenderPage, Track } from "./types";
import { NO_FILTERS, useAddress } from "./useAddress";

export function App() {
  const { filters, tender, buyer, filter, open, openBuyer } = useAddress();
  const [options, setOptions] = useState<FilterOptions | null>(null);
  const [report, setReport] = useState<Report | null>(null);
  const [track, setTrack] = useState<Track | null>(null);
  const [page, setPage] = useState<TenderPage | null>(null);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const query = JSON.stringify(filters);

  useEffect(() => {
    getFilterOptions().then(setOptions, () => setOptions(null));
    getReport().then(setReport, () => setReport(null));
    getTrack().then(setTrack, () => setTrack(null));
  }, [attempt]);

  useEffect(() => {
    const control = new AbortController();
    const timer = setTimeout(() => {
      getTenders(JSON.parse(query), control.signal).then(
        (found) => {
          setPage(found);
          setFailed(false);
        },
        (error: unknown) => {
          if (!control.signal.aborted) setFailed(error instanceof ApiError || error instanceof TypeError);
        },
      );
    }, 200);
    return () => {
      clearTimeout(timer);
      control.abort();
    };
  }, [query, attempt]);

  const names = new Map(options?.industries.map(({ id, name }) => [id, name]));
  const provinces = new Map(options?.provinces.map(({ id, name }) => [id, name]));
  const goTo = (number: number) => {
    filter({ page: number });
    document.getElementById("results")?.scrollIntoView();
  };
  const closeBuyer = useCallback(() => openBuyer(null), [openBuyer]);
  const closeTender = useCallback(() => open(null), [open]);

  return (
    <>
      <header className="top">
        <a className="brand" href="/">
          <img src="/icon.svg" alt="" width="28" height="28" />
          Tenderlytics
        </a>
        <nav aria-label="Na tej stronie">
          <a href="#mapa" onClick={() => (tender || buyer) && flushSync(closeTender)}>
            Mapa
          </a>
          <a href="#prognoza">Jak działa prognoza</a>
        </nav>
      </header>

      <main>
        <section className="intro">
          <h1>Przetargi, w których masz mniej rywali</h1>
          <p>
            Prognoza liczby ofert dla{" "}
            {report ? countOf(report.open, ["otwartego przetargu", "otwartych przetargów", "otwartych przetargów"]) : "otwartych przetargów"}{" "}
            z Biuletynu Zamówień Publicznych.
          </p>
        </section>

        <FilterBar filters={filters} options={options} onChange={filter} />

        <div className="columns" id="results">
          <section className="results" aria-label="Przetargi">
            {failed ? (
              <div className="message" role="alert">
                <p>Nie udało się wczytać przetargów.</p>
                <button type="button" onClick={() => setAttempt(attempt + 1)}>
                  Spróbuj ponownie
                </button>
              </div>
            ) : !page ? (
              <p className="message" role="status">
                Wczytuję przetargi…
              </p>
            ) : page.total === 0 ? (
              <div className="message">
                <p>Żaden otwarty przetarg nie pasuje do tych filtrów.</p>
                <button type="button" onClick={() => filter(NO_FILTERS)}>
                  Wyczyść filtry
                </button>
              </div>
            ) : (
              <>
                <div className="above">
                  <p role="status">{countOf(page.total, TENDERS)}</p>
                  <Feed filters={filters} label="Powiadamiaj o nowych" />
                </div>
                <TenderList tenders={page.tenders} industries={names} selected={tender} onOpen={open} />
                {page.pages > 1 && (
                  <nav className="pages" aria-label="Strony">
                    <button type="button" disabled={page.page <= 1} onClick={() => goTo(page.page - 1)}>
                      Poprzednia
                    </button>
                    <span>
                      {count(page.page)} z {count(page.pages)}
                    </span>
                    <button type="button" disabled={page.page >= page.pages} onClick={() => goTo(page.page + 1)}>
                      Następna
                    </button>
                  </nav>
                )}
              </>
            )}
          </section>

          {buyer ? (
            <Buyer key={buyer} id={buyer} tender={tender} industries={names} onOpen={open} onClose={closeBuyer} />
          ) : tender ? (
            <Details
              key={tender}
              id={tender}
              industries={names}
              provinces={provinces}
              onBuyer={openBuyer}
              onClose={closeTender}
            />
          ) : (
            <MarketMap
              industry={filters.industry}
              industryName={names.get(filters.industry)}
              selected={filters.province}
              onSelect={(province) => filter({ province })}
            />
          )}
        </div>

        <Quality report={report} track={track} onOpen={open} />
      </main>

      <footer>
        Dane: Biuletyn Zamówień Publicznych, Urząd Zamówień Publicznych. Projekt niezależny od UZP. Przed złożeniem
        oferty sprawdź oryginalne ogłoszenie.
      </footer>
    </>
  );
}
