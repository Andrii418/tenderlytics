import { useEffect, useRef, useState } from "react";
import { ApiError, getTender } from "./api";
import { OFFERS, TENDERS, amount, countOf, day, moment, percent, timeLeft } from "./format";
import { OffersChart } from "./OffersChart";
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
  onClose: () => void;
}

export function Details({ id, industries, provinces, onClose }: Props) {
  const [tender, setTender] = useState<TenderDetails | null>(null);
  const [problem, setProblem] = useState("");
  const panel = useRef<HTMLElement>(null);

  useEffect(() => {
    const control = new AbortController();
    getTender(id, control.signal).then(setTender, (error: unknown) => {
      if (control.signal.aborted) return;
      const missing = error instanceof ApiError && (error.status === 404 || error.status === 422);
      setProblem(missing ? "Nie ma takiego przetargu." : "Nie udało się wczytać przetargu.");
    });
    panel.current?.focus({ preventScroll: true });
    return () => control.abort();
  }, [id]);

  useEffect(() => {
    const close = (event: KeyboardEvent) => event.key === "Escape" && onClose();
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, [onClose]);

  return (
    <aside className="details" ref={panel} tabIndex={-1} aria-label="Szczegóły przetargu">
      <button type="button" className="close" onClick={onClose}>
        Zamknij
      </button>
      {tender ? (
        <Content tender={tender} industries={industries} provinces={provinces} />
      ) : (
        <p role="status">{problem || "Wczytuję szczegóły…"}</p>
      )}
    </aside>
  );
}

function yesNo(value: boolean | null): string {
  return value === null ? "brak informacji" : value ? "tak" : "nie";
}

function Content({ tender, industries, provinces }: { tender: TenderDetails } & Pick<Props, "industries" | "provinces">) {
  const { similar, buyer_history: buyer } = tender;
  return (
    <>
      <h2>{tender.title}</h2>
      <p className="buyer">
        {tender.buyer}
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
          <OffersChart shares={similar.shares} />
          <p>
            {buyer.tenders > 0 && buyer.small !== null
              ? `Ten zamawiający zakończył ${countOf(buyer.tenders, TENDERS)}. Najwyżej 2 oferty wpłynęły w ${percent(buyer.small)} z nich.`
              : "Ten zamawiający nie ma jeszcze zakończonych przetargów w naszej bazie."}
          </p>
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

      {tender.all_parts.length > 1 && <Parts parts={tender.all_parts} />}

      {similar.finished.length > 0 && (
        <section>
          <h3>Podobne zakończone przetargi</h3>
          <ul className="finished">
            {similar.finished.map((item) => (
              <li key={item.id}>
                <strong>{item.title}</strong>
                <span>
                  {item.city ?? item.buyer}, {day(item.published)}
                </span>
                <span>
                  {countOf(item.offers, OFFERS)}
                  {item.winning !== null && `, wygrana: ${amount(item.winning)}`}
                  {item.parts > 1 && " (część 1)"}
                </span>
              </li>
            ))}
          </ul>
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
              {part.description && `: ${part.description}`}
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
