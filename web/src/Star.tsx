import { t } from "./text";

export function Star({ on, label, onClick }: { on: boolean; label?: boolean; onClick: () => void }) {
  const text = on ? t.saved : t.save;
  return (
    <button type="button" className="star" aria-pressed={on} title={text} aria-label={text} onClick={onClick}>
      <svg viewBox="0 0 24 24" width="22" height="22" aria-hidden="true">
        <path d="M12 3.6l2.6 5.3 5.8.8-4.2 4.1 1 5.8-5.2-2.7-5.2 2.7 1-5.8-4.2-4.1 5.8-.8z" />
      </svg>
      {label && <span>{on ? t.savedShort : t.saveShort}</span>}
    </button>
  );
}
