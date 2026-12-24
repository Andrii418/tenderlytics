import { useEffect, useState } from "react";
import { getBuyer, isMissing } from "./api";
import { Feed } from "./Feed";
import { Finished } from "./Finished";
import { amount, count, countOf, percent, timeLeft } from "./format";
import { OffersChart } from "./OffersChart";
import { Panel } from "./Panel";
import { t } from "./text";
import type { BuyerProfile, Names } from "./types";

const FEW_TENDERS = 10;

interface Props {
  id: number;
  tender: string | null;
  names: Names;
  onOpen: (tender: string) => void;
  onClose: () => void;
}

export function Buyer({ id, tender, names, onOpen, onClose }: Props) {
  const [buyer, setBuyer] = useState<BuyerProfile | null>(null);
  const [problem, setProblem] = useState("");

  useEffect(() => {
    const control = new AbortController();
    getBuyer(id, control.signal).then(setBuyer, (error: unknown) => {
      if (control.signal.aborted) return;
      setProblem(isMissing(error) ? t.noBuyer : t.buyerFailed);
    });
    return () => control.abort();
  }, [id]);

  return (
    <Panel label={t.buyerProfile} closeLabel={tender ? t.back : t.close} onClose={onClose}>
      {buyer ? (
        <Profile buyer={buyer} names={names} onOpen={onOpen} />
      ) : (
        <p role="status">{problem || t.loadingBuyer}</p>
      )}
    </Panel>
  );
}

function Profile({ buyer, names, onOpen }: { buyer: BuyerProfile } & Pick<Props, "names" | "onOpen">) {
  const { offers } = buyer;
  return (
    <>
      <h2>{buyer.name}</h2>
      {buyer.city && <p className="buyer">{buyer.city}</p>}

      {buyer.finished === 0 || offers.tenders === 0 ? (
        <p className="empty">{t.buyerUnknown}</p>
      ) : (
        <>
          <dl className="compare">
            <Comparison
              name={t.fewOffers}
              here={offers.shares[0] + offers.shares[1] + offers.shares[2]}
              everywhere={buyer.small_everywhere}
            />
            <Comparison name={t.cancelledTenders} here={buyer.cancelled} everywhere={buyer.cancelled_everywhere} />
          </dl>
          <p className="note">
            {buyer.finished < FEW_TENDERS
              ? t.fewTenders(countOf(buyer.finished, t.tenders))
              : t.basedOn(count(buyer.finished))}
          </p>

          <section>
            <h3>{t.howManyOffers}</h3>
            <OffersChart shares={offers.shares} of={t.ofBuyer} />
            {offers.prices && <p>{t.buyerPrices(amount(offers.prices[0]), amount(offers.prices[2]))}</p>}
          </section>

          {buyer.industries.length > 0 && (
            <section>
              <h3>{t.buys}</h3>
              <table className="industries">
                <thead>
                  <tr>
                    <th scope="col">{t.industry}</th>
                    <th scope="col">{t.results}</th>
                    <th scope="col">{t.smallCompetition}</th>
                    <th scope="col">{t.averageInPoland}</th>
                  </tr>
                </thead>
                <tbody>
                  {buyer.industries.map((row) => (
                    <tr key={row.industry}>
                      <th scope="row">{names.industries.get(row.industry) ?? t.otherIndustry}</th>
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
        <h3>{t.openOnes(count(buyer.open))}</h3>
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
          <p>{t.nothingOpen}</p>
        )}
        <Feed filters={{ buyer: buyer.id }} label={t.notifyBuyer} />
      </section>

      {buyer.recent.length > 0 && (
        <section>
          <h3>{t.recentlyFinished}</h3>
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
        {everywhere !== null && <span>{t.inPoland(percent(everywhere))}</span>}
      </dd>
    </div>
  );
}
