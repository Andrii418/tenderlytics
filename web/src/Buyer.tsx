import { useEffect, useState } from "react";
import { getBuyer, isMissing } from "./api";
import { Feed } from "./Feed";
import { Finished } from "./Finished";
import { TENDERS, amount, count, countOf, percent, timeLeft } from "./format";
import { OffersChart } from "./OffersChart";
import { Panel } from "./Panel";
import type { BuyerProfile } from "./types";

const FEW_TENDERS = 10;

interface Props {
  id: number;
  tender: string | null;
  industries: Map<string, string>;
  onOpen: (tender: string) => void;
  onClose: () => void;
}

export function Buyer({ id, tender, industries, onOpen, onClose }: Props) {
  const [buyer, setBuyer] = useState<BuyerProfile | null>(null);
  const [problem, setProblem] = useState("");

  useEffect(() => {
    const control = new AbortController();
    getBuyer(id, control.signal).then(setBuyer, (error: unknown) => {
      if (control.signal.aborted) return;
      setProblem(isMissing(error) ? "Nie ma takiego zamawiającego." : "Nie udało się wczytać profilu.");
    });
    return () => control.abort();
  }, [id]);

  return (
    <Panel label="Profil zamawiającego" closeLabel={tender ? "Wróć do przetargu" : "Zamknij"} onClose={onClose}>
      {buyer ? (
        <Profile buyer={buyer} industries={industries} onOpen={onOpen} />
      ) : (
        <p role="status">{problem || "Wczytuję profil…"}</p>
      )}
    </Panel>
  );
}

function Profile({ buyer, industries, onOpen }: { buyer: BuyerProfile } & Pick<Props, "industries" | "onOpen">) {
  const { offers } = buyer;
  return (
    <>
      <h2>{buyer.name}</h2>
      {buyer.city && <p className="buyer">{buyer.city}</p>}

      {buyer.finished === 0 || offers.tenders === 0 ? (
        <p className="empty">Ten zamawiający nie ma jeszcze zakończonych przetargów w naszej bazie.</p>
      ) : (
        <>
          <dl className="compare">
            <Comparison
              name="Przetargi z najwyżej 2 ofertami"
              here={offers.shares[0] + offers.shares[1] + offers.shares[2]}
              everywhere={buyer.small_everywhere}
            />
            <Comparison name="Unieważnione przetargi" here={buyer.cancelled} everywhere={buyer.cancelled_everywhere} />
          </dl>
          <p className="note">
            {buyer.finished < FEW_TENDERS
              ? `To tylko ${countOf(buyer.finished, TENDERS)}, więc traktuj te liczby ostrożnie.`
              : `Na podstawie ${count(buyer.finished)} zakończonych przetargów.`}
          </p>

          <section>
            <h3>Ile ofert dostaje</h3>
            <OffersChart shares={offers.shares} of="przetargów tego zamawiającego" />
            {offers.prices && (
              <p>
                Połowa wygranych ofert mieściła się między <b>{amount(offers.prices[0])}</b> a{" "}
                <b>{amount(offers.prices[2])}</b>.
              </p>
            )}
          </section>

          {buyer.industries.length > 0 && (
            <section>
              <h3>Co najczęściej kupuje</h3>
              <table className="industries">
                <thead>
                  <tr>
                    <th scope="col">Branża</th>
                    <th scope="col">Przetargi</th>
                    <th scope="col">Mała konkurencja</th>
                    <th scope="col">Średnio w Polsce</th>
                  </tr>
                </thead>
                <tbody>
                  {buyer.industries.map((row) => (
                    <tr key={row.industry}>
                      <th scope="row">{industries.get(row.industry) ?? "Inna"}</th>
                      <td>{count(row.tenders)}</td>
                      <td>{percent(row.small)}</td>
                      <td>{row.everywhere === null ? "–" : percent(row.everywhere)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          )}
        </>
      )}

      <section>
        <h3>Otwarte przetargi ({count(buyer.open)})</h3>
        {buyer.tenders.length > 0 ? (
          <ul className="parts">
            {buyer.tenders.map((tender) => (
              <li key={tender.id}>
                <b>{percent(tender.chance ?? 0)}</b>
                <span>
                  <button type="button" className="link" onClick={() => onOpen(tender.id)}>
                    {tender.title}
                  </button>{" "}
                  {tender.deadline && timeLeft(tender.deadline)}
                </span>
              </li>
            ))}
          </ul>
        ) : (
          <p>Teraz nie prowadzi żadnego przetargu z naszej listy.</p>
        )}
        <Feed filters={{ buyer: buyer.id }} label="Powiadamiaj o nowych przetargach" />
      </section>

      {buyer.recent.length > 0 && (
        <section>
          <h3>Ostatnio zakończone</h3>
          <Finished tenders={buyer.recent} showPlace={false} />
        </section>
      )}
    </>
  );
}

function Comparison({ name, here, everywhere }: { name: string; here: number | null; everywhere: number | null }) {
  return (
    <div>
      <dt>{name}</dt>
      <dd>
        <b>{here === null ? "–" : percent(here)}</b>
        {everywhere !== null && <span>w Polsce {percent(everywhere)}</span>}
      </dd>
    </div>
  );
}
