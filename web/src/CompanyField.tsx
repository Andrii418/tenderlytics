import { t } from "./text";

const LONGEST = 300;

export function CompanyField({ text, onChange }: { text: string; onChange: (text: string) => void }) {
  return (
    <div className="company">
      <label htmlFor="company">{t.company}</label>
      <textarea
        id="company"
        rows={2}
        maxLength={LONGEST}
        value={text}
        placeholder={t.companyHint}
        aria-describedby="company-help"
        onChange={(event) => onChange(event.target.value)}
      />
      <p id="company-help">{t.companyPrivacy}</p>
      {!text && (
        <ul aria-label={t.companyExamples}>
          {t.examples.map((example) => (
            <li key={example}>
              <button type="button" onClick={() => onChange(example)}>
                {example}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
