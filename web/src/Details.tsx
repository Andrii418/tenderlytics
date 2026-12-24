import { useEffect, useState } from "react";
import { calendarAddress, getTender, isMissing } from "./api";
import { Finished } from "./Finished";
import { amount, count, countOf, day, moment, percent, timeLeft } from "./format";
import { OffersChart } from "./OffersChart";
import { Panel } from "./Panel";
import { Reasons } from "./Reasons";
import { Star } from "./Star";
import { Terms } from "./Terms";
import { t } from "./text";
import type { Names, Tender, TenderDetails, TenderPart } from "./types";
import type { Saved } from "./useSaved";

const FIRST_PARTS = 5;
const CLOSED_MARKET = 0.7;

interface Props {
  id: string;
  names: Names;
  saved: Saved;
  tested: { inside: number } | null;
  onSave: (tender: Tender) => void;
  onBuyer: (buyer: number) => void;
  onClose: () => void;
}

const noticeAddress = ({ source, notice_id, number }: TenderDetails) =>
  source === "TED"
    ? `https://ted.europa.eu/${t.locale.slice(0, 2)}/notice/-/detail/${number}`
    : `https://ezamowienia.gov.pl/mo-client-board/bzp/notice-details/id/${notice_id}`;

export function Details({ id, onClose, ...rest }: Props) {
  const [tender, setTender] = useState<TenderDetails | null>(null);
  const [problem, setProblem] = useState("");

  useEffect(() => {
    const control = new AbortController();
    getTender(id, control.signal).then(setTender, (error: unknown) => {
      if (control.signal.aborted) return;
      setProblem(isMissing(error) ? t.noTender : t.tenderFailed);
    });
    return () => control.abort();
  }, [id]);

  return (
    <Panel label={t.details} closeLabel={t.close} onClose={onClose}>
      {tender ? <Content tender={tender} {...rest} /> : <p role="status">{problem || t.loadingDetails}</p>}
    </Panel>
  );
}

function outcome({ offers, cancelled, winning }: TenderPart): string {
  return [
    offers !== null && t.offersCount(count(offers)),
    winning !== null && !cancelled && t.won(amount(winning)),
    cancelled && t.cancelled,
  ]
    .filter(Boolean)
    .join(" ");
}

type ContentProps = { tender: TenderDetails } & Omit<Props, "id" | "onClose">;

function Content({ tender, names, saved, tested, onSave, onBuyer }: ContentProps) {
  const { similar, buyer_id: buyer, all_parts: parts, changed } = tender;
  const result = parts.length === 1 && outcome(parts[0]);
  const isOpen = tender.deadline !== null && new Date(tender.deadline).getTime() > Date.now();
  return (
    <>
      <h2 lang="pl">{tender.title}</h2>
      <p className="buyer">
        {buyer === null ? (
          tender.buyer
        ) : (
          <button type="button" className="link" onClick={() => onBuyer(buyer)}>
            {tender.buyer}
          </button>
        )}
        {tender.city && <span>{tender.city}</span>}
      </p>

      {tender.chance !== null && (
        <div className="forecast">
          <b>{percent(tender.chance)}</b>
          <p>
            {t.chanceOfFew}
            {tender.parts > 1 && <span> {t.averageOfParts}</span>}
          </p>
        </div>
      )}

      {result && (
        <p className="outcome">
          <b>{t.result}</b> {result}
        </p>
      )}

      {tender.first_deadline && tender.deadline ? (
        <p className="warning">{t.deadlineMoved(moment(tender.first_deadline), moment(tender.deadline))}</p>
      ) : (
        changed && <p className="warning">{t.noticeChanged(changed.slice(0, 3).map(day).join(", "))}</p>
      )}
      {similar.shares[1] >= CLOSED_MARKET && <p className="warning">{t.closedMarket}</p>}

      <div className="actions">
        <a className="official" href={noticeAddress(tender)} target="_blank" rel="noreferrer">
          {t.official}
        </a>
        <Star on={saved[tender.id] !== undefined} label onClick={() => onSave(tender)} />
        {isOpen && (
          <a className="quiet" href={calendarAddress([tender.id])} download="tenderlytics.ics">
            {t.calendar}
          </a>
        )}
      </div>

      <dl className="summary">
        {tender.deadline && (
          <div>
            <dt>{t.deadline}</dt>
            <dd>
              {moment(tender.deadline)} ({timeLeft(tender.deadline)})
            </dd>
          </div>
        )}
        <div>
          <dt>{t.kind}</dt>
          <dd>{names.kinds.get(tender.kind) ?? tender.kind}</dd>
        </div>
        {tender.industry && (
          <div>
            <dt>{t.industry}</dt>
            <dd>{names.industries.get(tender.industry) ?? t.otherIndustry}</dd>
          </div>
        )}
        {tender.province && (
          <div>
            <dt>{t.province}</dt>
            <dd>{names.provinces.get(tender.province) ?? tender.province}</dd>
          </div>
        )}
        <div>
          <dt>{t.number}</dt>
          <dd>{tender.number}</dd>
        </div>
      </dl>

      <section>
        <h3>{t.why}</h3>
        <Reasons tender={tender} names={names} />
        {similar.tenders > 0 && (
          <>
            <h4>{t.similar(similar.exact, countOf(similar.tenders, t.tenders))}</h4>
            <OffersChart shares={similar.shares} of={t.ofSimilar} />
          </>
        )}
        {buyer !== null && (
          <button type="button" onClick={() => onBuyer(buyer)}>
            {t.seeBuyer}
          </button>
        )}
      </section>

      <Terms tender={tender} />
      <Prices tender={tender} tested={tested} />

      {parts.length > 1 && <Parts parts={parts} />}

      {similar.finished.length > 0 && (
        <section>
          <h3>{t.finished}</h3>
          <Finished tenders={similar.finished} showPlace />
        </section>
      )}
    </>
  );
}

function Prices({ tender: { similar, all_parts: parts }, tested }: Pick<ContentProps, "tender" | "tested">) {
  const { low, high } = parts[0] ?? {};
  const estimated = parts.length === 1 && low && high && tested ? { low, high, tested } : null;
  if (!estimated && !similar.prices) return null;
  return (
    <section>
      <h3>{estimated ? t.estimate : t.prices}</h3>
      {estimated && (
        <>
          <p>
            <b>{t.estimateRange(amount(estimated.low), amount(estimated.high))}</b>
          </p>
          <p className="note">{t.estimateNote(percent(estimated.tested.inside))}</p>
        </>
      )}
      {similar.prices && (
        <>
          <p>
            {t.pricesRange(amount(similar.prices[0]), amount(similar.prices[2]))}
            {similar.price_gap !== null &&
              similar.price_gap >= 1.01 &&
              ` ${t.priceGap(percent(similar.price_gap - 1))}`}
          </p>
          <p className="note">{t.pricesNote}</p>
        </>
      )}
    </section>
  );
}

function Parts({ parts }: { parts: TenderPart[] }) {
  const [all, setAll] = useState(false);
  const sorted = [...parts].sort((a, b) => (b.chance ?? 0) - (a.chance ?? 0));
  return (
    <section>
      <h3>{t.allParts}</h3>
      <p>{t.partsHelp}</p>
      <ul className="parts">
        {(all ? sorted : sorted.slice(0, FIRST_PARTS)).map((part) => (
          <li key={part.part}>
            <b>{part.chance === null ? "–" : percent(part.chance)}</b>
            <span>
              {t.part(String(part.part))}
              {part.description && `: ${part.description}`} <b>{outcome(part)}</b>
            </span>
          </li>
        ))}
      </ul>
      {parts.length > FIRST_PARTS && (
        <button type="button" onClick={() => setAll(!all)}>
          {all ? t.showLess : t.showAll(count(parts.length))}
        </button>
      )}
    </section>
  );
}
