import { useState } from "react";
import { feedAddress } from "./api";
import type { Filters } from "./types";

interface Props {
  filters: Partial<Filters> & { buyer?: number };
  label: string;
}

export function Feed({ filters, label }: Props) {
  const [copied, setCopied] = useState("");
  const address = feedAddress(filters);
  const copy = () => navigator.clipboard.writeText(address).then(() => setCopied(address));
  return (
    <details className="feed">
      <summary>{label}</summary>
      <div>
        <p>
          Dodaj ten adres do czytnika RSS, np. Feedly albo Thunderbird. Nowe przetargi pojawią się tam same, dwa razy
          dziennie.
        </p>
        <div className="address">
          <input readOnly value={address} aria-label="Adres kanału RSS" onFocus={(event) => event.target.select()} />
          <button type="button" onClick={copy}>
            {copied === address ? "Skopiowano" : "Kopiuj"}
          </button>
        </div>
      </div>
    </details>
  );
}
