import { count, countOf, day, percent } from "./format";
import { Ranges } from "./Ranges";
import { language, t } from "./text";
import { Track } from "./Track";
import type { Report, Source, Track as TrackRecord } from "./types";

const SOURCES: Record<Source, { pl: string; en: string }> = {
  BZP: { pl: "Krajowe", en: "National" },
  TED: { pl: "Unijne", en: "EU-wide" },
};

interface Props {
  report: Report | null;
  track: TrackRecord | null;
  onOpen: (tender: string) => void;
}

const share = (value: number | null) => (value === null ? "–" : percent(value));

export function Quality({ report, track, onOpen }: Props) {
  const quality = report?.quality;
  if (!report || !quality) return null;
  const { model, industry_average: average, tested_on: test, sources = {} } = quality;
  const separate = Object.entries(sources) as [Source, NonNullable<(typeof sources)[Source]>][];
  return (
    <section className="quality" id="prognoza">
      <h2>{t.quality}</h2>
      <p>{t.qualityIntro(report.since ? day(report.since) : "", countOf(test.tenders, t.tenders))}</p>
      <table>
        <thead>
          <tr>
            <th scope="col">{t.test}</th>
            <th scope="col">{t.industryAverage}</th>
            <th scope="col">{t.model}</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <th scope="row">{t.marks}</th>
            <td>{t.ofTenders(percent(average.confident_share))}</td>
            <td>{t.ofTenders(percent(model.confident_share))}</td>
          </tr>
          <tr>
            <th scope="row">{t.marksRight}</th>
            <td>{share(average.confident_and_right)}</td>
            <td>{share(model.confident_and_right)}</td>
          </tr>
          <tr>
            <th scope="row">{t.levelRight}</th>
            <td>{percent(average.accuracy)}</td>
            <td>{percent(model.accuracy)}</td>
          </tr>
        </tbody>
      </table>
      {separate.length > 1 && (
        <table className="sources">
          <caption>{t.bySource}</caption>
          <thead>
            <tr>
              <th scope="col">{t.test}</th>
              {separate.map(([source]) => (
                <th key={source} scope="col">
                  {SOURCES[source][language]}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            <tr>
              <th scope="row">{t.tested}</th>
              {separate.map(([source, { tenders }]) => (
                <td key={source}>{count(tenders)}</td>
              ))}
            </tr>
            <tr>
              <th scope="row">{t.settled}</th>
              {separate.map(([source, { settled }]) => (
                <td key={source}>{percent(settled)}</td>
              ))}
            </tr>
            <tr>
              <th scope="row">{t.reallyFew}</th>
              {separate.map(([source, { small }]) => (
                <td key={source}>{percent(small)}</td>
              ))}
            </tr>
            <tr>
              <th scope="row">{t.marks}</th>
              {separate.map(([source, { model: own }]) => (
                <td key={source}>{percent(own.confident_share)}</td>
              ))}
            </tr>
            <tr>
              <th scope="row">{t.marksRight}</th>
              {separate.map(([source, { model: own }]) => (
                <td key={source}>{share(own.confident_and_right)}</td>
              ))}
            </tr>
          </tbody>
        </table>
      )}
      {model.ranges && <Ranges tested={model.ranges} live={track?.ranges ?? []} />}
      {track && <Track track={track} onOpen={onOpen} />}
      <h3>{t.remember}</h3>
      <ul className="limits">
        {t.limits(percent(test.levels.small)).map((limit) => (
          <li key={limit}>{limit}</li>
        ))}
      </ul>
    </section>
  );
}
