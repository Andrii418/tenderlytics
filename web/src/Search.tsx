import { useEffect, useState } from "react";
import { ApiError, getTenders } from "./api";
import { Feed } from "./Feed";
import { count, countOf } from "./format";
import { type ListProps, TenderList } from "./TenderList";
import { t } from "./text";
import type { Filters, TenderPage } from "./types";
import { NO_FILTERS } from "./useAddress";

interface Props extends ListProps {
  filters: Filters;
  onFilter: (change: Partial<Filters>) => void;
}

export function Search({ filters, onFilter, ...list }: Props) {
  const [page, setPage] = useState<TenderPage | null>(null);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const query = JSON.stringify(filters);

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

  const goTo = (number: number) => {
    onFilter({ page: number });
    document.getElementById("results")?.scrollIntoView();
  };

  if (failed) return <Failed onRetry={() => setAttempt(attempt + 1)} />;
  if (!page) {
    return (
      <p className="message" role="status">
        {t.loading}
      </p>
    );
  }
  if (page.total === 0) {
    return (
      <div className="message">
        <p>{t.nothingFound}</p>
        <button type="button" onClick={() => onFilter(NO_FILTERS)}>
          {t.clearFilters}
        </button>
      </div>
    );
  }
  return (
    <>
      <div className="above">
        <p role="status">{countOf(page.total, t.tenders)}</p>
        <Feed filters={filters} label={t.notify} />
      </div>
      <TenderList tenders={page.tenders} {...list} />
      {page.pages > 1 && (
        <nav className="pages" aria-label={t.pages}>
          <button type="button" disabled={page.page <= 1} onClick={() => goTo(page.page - 1)}>
            {t.previous}
          </button>
          <span>{t.pageOf(count(page.page), count(page.pages))}</span>
          <button type="button" disabled={page.page >= page.pages} onClick={() => goTo(page.page + 1)}>
            {t.next}
          </button>
        </nav>
      )}
    </>
  );
}

export function Failed({ onRetry }: { onRetry: () => void }) {
  return (
    <div className="message" role="alert">
      <p>{t.loadingFailed}</p>
      <button type="button" onClick={onRetry}>
        {t.tryAgain}
      </button>
    </div>
  );
}
