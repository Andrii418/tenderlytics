import { count, day, percent } from "./format";
import type { Report } from "./types";

export function Quality({ report }: { report: Report | null }) {
  const quality = report?.quality;
  if (!report || !quality) return null;
  const { model, industry_average: average, tested_on: test } = quality;
  return (
    <section className="quality" id="prognoza">
      <h2>Jak dobra jest ta prognoza</h2>
      <p>
        Model uczy się na zakończonych przetargach
        {report.since && ` od ${day(report.since)}`}. Sprawdziliśmy go na{" "}
        {count(test.tenders)} późniejszych przetargach, których wcześniej nie widział.
      </p>
      <table>
        <thead>
          <tr>
            <th scope="col">Wynik sprawdzianu</th>
            <th scope="col">Średnia branży</th>
            <th scope="col">Model</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <th scope="row">Wskazuje przetargi z szansą co najmniej 80%</th>
            <td>{percent(average.confident_share)} przetargów</td>
            <td>{percent(model.confident_share)} przetargów</td>
          </tr>
          <tr>
            <th scope="row">Ile z tych wskazań się sprawdziło</th>
            <td>{average.confident_and_right === null ? "–" : percent(average.confident_and_right)}</td>
            <td>{model.confident_and_right === null ? "–" : percent(model.confident_and_right)}</td>
          </tr>
          <tr>
            <th scope="row">Trafia, czy ofert będzie 0–2, 3–5 czy więcej</th>
            <td>{percent(average.accuracy)}</td>
            <td>{percent(model.accuracy)}</td>
          </tr>
        </tbody>
      </table>
      <ul>
        <li>Mała konkurencja to najwyżej 2 oferty. W sprawdzianie tyle wpłynęło w {percent(test.levels.small)} przetargów.</li>
        <li>Mało ofert nie zawsze znaczy łatwy przetarg. W usługach pocztowych prawie zawsze startuje jedna firma.</li>
        <li>Model słabo rozpoznaje przetargi z bardzo dużą liczbą ofert.</li>
        <li>Obejmujemy tylko ogłoszenia z Biuletynu Zamówień Publicznych, bez największych przetargów unijnych.</li>
        <li>Zamawiający może zmienić termin lub warunki. Obowiązuje oryginalne ogłoszenie.</li>
      </ul>
    </section>
  );
}
