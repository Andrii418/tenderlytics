import { useEffect, useState } from "react";
import { getTender, isMissing } from "./api";
import { Finished } from "./Finished";
import { TENDERS, amount, countOf, moment, percent, timeLeft } from "./format";
import { OffersChart } from "./OffersChart";
import { Panel } from "./Panel";
import type { Kind, TenderDetails, TenderPart } from "./types";

const KINDS: Record<Kind, string> = {
  Works: "Roboty budowlane",
  Delivery: "Dostawy",
  Services: "Usługi",
};
const FIRST_PARTS = 5;
const CLOSED_MARKET = 0.7;
const NOTICE_URL = "https://ezamowienia.gov.pl/mo-client-board/bzp/notice-details/id/";

interface Props {
  id: string;
  industries: Map<string, string>;
  provinces: Map<string, string>;
  onBuyer: (buyer: number) => void;
  onClose: () => void;
}

export function Details({ id, industries, provinces, onBuyer, onClose }: Props) {
  const [tender, setTender] = useState<TenderDetails | null>(null);
  const [problem, setProblem] = useState("");

  useEffect(() => {
    const control = new AbortController();
    getTender(id, control.signal).then(setTender, (error: unknown) => {
      if (control.signal.aborted) return;
      setProblem(isMissing(error) ? "Nie ma takiego przetargu." : "Nie udało się wczytać przetargu.");
    });
    return () => control.abort();
  }, [id]);

  return (
    <Panel label="Szczegóły przetargu" closeLabel="Zamknij" onClose={onClose}>
      {tender ? (
        <Content tender={tender} industries={industries} provinces={provinces} onBuyer={onBuyer} />
      ) : (
        <p role="status">{problem || "Wczytuję szczegóły…"}</p>
      )}
    </Panel>
  );
}

function yesNo(value: boolean | null): string {
  return value === null ? "brak informacji" : value ? "tak" : "nie";
}

function outcome({ offers, cancelled }: TenderPart): string {
  const received = offers === null ? "" : `Liczba ofert: ${offers}.`;
  return [received, cancelled && "Unieważniono."].filter(Boolean).join(" ");
}

type ContentProps = { tender: TenderDetails } & Omit<Props, "id" | "onClose">;

function Content({ tender, industries, provinces, onBuyer }: ContentProps) {
  const { similar, buyer_history: buyer, all_parts: parts } = tender;
  const result = parts.length === 1 && outcome(parts[0]);
  return (
    <>
      <h2>{tender.title}</h2>
      <p className="buyer">
        <button type="button" className="link" onClick={() => onBuyer(tender.buyer_id)}>
          {tender.buyer}
        </button>
        {tender.city && `, ${tender.city}`}
      </p>

      {tender.chance !== null && (
        <div className="forecast">
          <b>{percent(tender.chance)}</b>
          <p>
            szans, że wpłyną najwyżej 2 oferty
            {tender.parts > 1 && <span> (średnio dla wszystkich części)</span>}
          </p>
        </div>
      )}

      {result && (
        <p className="outcome">
          <b>Wynik.</b> {result}
        </p>
      )}

      {similar.shares[1] >= CLOSED_MARKET && (
        <p className="warning">
          W tej kategorii zwykle startuje tylko jedna firma. Sprawdź, czy rynek jest otwarty dla nowych wykonawców.
        </p>
      )}

      <a className="official" href={NOTICE_URL + tender.notice_id} target="_blank" rel="noreferrer">
        Otwórz oryginalne ogłoszenie
      </a>

      <dl className="summary">
        {tender.deadline && (
          <div>
            <dt>Termin składania ofert</dt>
            <dd>
              {moment(tender.deadline)} ({timeLeft(tender.deadline)})
            </dd>
          </div>
        )}
        <div>
          <dt>Rodzaj</dt>
          <dd>{KINDS[tender.kind] ?? tender.kind}</dd>
        </div>
        {tender.industry && (
          <div>
            <dt>Branża</dt>
            <dd>{industries.get(tender.industry) ?? "Inna"}</dd>
          </div>
        )}
        {tender.province && (
          <div>
            <dt>Województwo</dt>
            <dd>{provinces.get(tender.province) ?? tender.province}</dd>
          </div>
        )}
        <div>
          <dt>Wadium</dt>
          <dd>{yesNo(tender.deposit)}</dd>
        </div>
        <div>
          <dt>Zabezpieczenie umowy</dt>
          <dd>{yesNo(tender.security)}</dd>
        </div>
        <div>
          <dt>Numer ogłoszenia</dt>
          <dd>{tender.number}</dd>
        </div>
      </dl>

      {similar.tenders > 0 && (
        <section>
          <h3>Skąd ten wynik</h3>
          <p>
            Model porównuje ogłoszenie z wcześniejszymi przetargami. Wykres pokazuje, ile ofert wpływało w tej samej{" "}
            {similar.exact ? "kategorii" : "branży"} ({countOf(similar.tenders, TENDERS)}).
          </p>
          <OffersChart shares={similar.shares} of="podobnych przetargów" />
          <p>
            {buyer.tenders > 0 && buyer.small !== null
              ? `Ten zamawiający zakończył ${countOf(buyer.tenders, TENDERS)}. Najwyżej 2 oferty wpłynęły w ${percent(buyer.small)} z nich.`
              : "Ten zamawiający nie ma jeszcze zakończonych przetargów w naszej bazie."}
          </p>
          <button type="button" onClick={() => onBuyer(tender.buyer_id)}>
            Zobacz profil zamawiającego
          </button>
        </section>
      )}

      {similar.prices && (
        <section>
          <h3>Za ile wygrywano</h3>
          <p>
            Połowa wygranych ofert mieściła się między <b>{amount(similar.prices[0])}</b> a{" "}
            <b>{amount(similar.prices[2])}</b>. Środkowa wartość to {amount(similar.prices[1])}.
          </p>
          {similar.price_gap !== null && similar.price_gap >= 1.01 && (
            <p>
              Najdroższa oferta była zwykle o {percent(similar.price_gap - 1)} wyższa od najtańszej.
            </p>
          )}
          <p className="note">Przetargi różnią się wielkością, więc to punkt odniesienia, a nie podpowiedź ceny.</p>
        </section>
      )}

      {parts.length > 1 && <Parts parts={parts} />}

      {similar.finished.length > 0 && (
        <section>
          <h3>Podobne zakończone przetargi</h3>
          <Finished tenders={similar.finished} showPlace />
        </section>
      )}
    </>
  );
}

function Parts({ parts }: { parts: TenderPart[] }) {
  const [all, setAll] = useState(false);
  const sorted = [...parts].sort((a, b) => (b.chance ?? 0) - (a.chance ?? 0));
  return (
    <section>
      <h3>Części zamówienia</h3>
      <p>Ofertę możesz zwykle złożyć na wybrane części. Najpierw te z największą szansą.</p>
      <ul className="parts">
        {(all ? sorted : sorted.slice(0, FIRST_PARTS)).map((part) => (
          <li key={part.part}>
            <b>{part.chance === null ? "–" : percent(part.chance)}</b>
            <span>
              Część {part.part}
              {part.description && `: ${part.description}`} <b>{outcome(part)}</b>
            </span>
          </li>
        ))}
      </ul>
      {parts.length > FIRST_PARTS && (
        <button type="button" onClick={() => setAll(!all)}>
          {all ? "Pokaż mniej" : `Pokaż wszystkie (${parts.length})`}
        </button>
      )}
    </section>
  );
}
