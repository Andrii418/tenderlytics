import { useState } from "react";
import { t } from "./text";

export function CopyAddress({ address, label }: { address: string; label: string }) {
  const [copied, setCopied] = useState("");
  const copy = () => navigator.clipboard.writeText(address).then(() => setCopied(address));
  return (
    <div className="address">
      <input readOnly value={address} aria-label={label} onFocus={(event) => event.target.select()} />
      <button type="button" onClick={copy}>
        {copied === address ? t.copied : t.copy}
      </button>
    </div>
  );
}
