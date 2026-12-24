import { feedAddress } from "./api";
import { CopyAddress } from "./CopyAddress";
import { t } from "./text";
import type { Filters } from "./types";

interface Props {
  filters: Partial<Filters> & { buyer?: number };
  label: string;
}

export function Feed({ filters, label }: Props) {
  return (
    <details className="feed">
      <summary>{label}</summary>
      <div>
        <p>{t.feedHelp}</p>
        <CopyAddress address={feedAddress(filters)} label={t.feedAddress} />
      </div>
    </details>
  );
}
