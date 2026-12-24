import { useEffect, useState } from "react";
import { calendarAddress, getChosen } from "./api";
import { CopyAddress } from "./CopyAddress";
import { countOf, moment } from "./format";
import { Failed } from "./Search";
import { type ListProps, TenderList } from "./TenderList";
import { t } from "./text";
import type { Tender } from "./types";

const time = (tender: Tender) => {
  const deadline = tender.deadline ? new Date(tender.deadline).getTime() : 0;
  return deadline < Date.now() ? Number.MAX_SAFE_INTEGER - deadline : deadline;
};

const moved = (before: string | null | undefined, now: string | null) =>
  before && now && new Date(before).getTime() !== new Date(now).getTime();

export function SavedList(list: ListProps) {
  const { saved } = list;
  const [tenders, setTenders] = useState<Tender[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [attempt, setAttempt] = useState(0);
  const ids = JSON.stringify(Object.keys(saved));

  useEffect(() => {
    const wanted: string[] = JSON.parse(ids);
    if (wanted.length === 0) {
      setTenders([]);
      return;
    }
    const control = new AbortController();
    getChosen(wanted, control.signal).then(
      (found) => {
        setTenders(found.sort((a, b) => time(a) - time(b)));
        setFailed(false);
      },
      () => {
        if (!control.signal.aborted) setFailed(true);
      },
    );
    return () => control.abort();
  }, [ids, attempt]);

  if (Object.keys(saved).length === 0) return <p className="message">{t.savedEmpty}</p>;
  if (failed) return <Failed onRetry={() => setAttempt(attempt + 1)} />;
  if (!tenders) {
    return (
      <p className="message" role="status">
        {t.loading}
      </p>
    );
  }
  const address = calendarAddress(tenders.map(({ id }) => id));
  const notes = new Map(
    tenders
      .filter(({ id, deadline }) => moved(saved[id], deadline))
      .map(({ id }) => [id, t.newDeadline(moment(saved[id]!))]),
  );
  return (
    <>
      <div className="above">
        <p role="status">
          {countOf(tenders.length, t.tenders)}. {t.savedNote}
        </p>
        <details className="feed">
          <summary>{t.calendarAll}</summary>
          <div>
            <p>{t.calendarHelp}</p>
            <CopyAddress address={address} label={t.calendarAddress} />
            <a href={address} download="tenderlytics.ics">
              {t.calendarDownload}
            </a>
          </div>
        </details>
      </div>
      <TenderList tenders={tenders} notes={notes} {...list} />
    </>
  );
}
