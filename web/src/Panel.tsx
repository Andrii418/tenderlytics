import { useEffect, useRef, type ReactNode } from "react";

interface Props {
  label: string;
  closeLabel: string;
  onClose: () => void;
  children: ReactNode;
}

export function Panel({ label, closeLabel, onClose, children }: Props) {
  const panel = useRef<HTMLElement>(null);

  useEffect(() => {
    panel.current?.focus({ preventScroll: true });
  }, []);

  useEffect(() => {
    const close = (event: KeyboardEvent) => event.key === "Escape" && onClose();
    window.addEventListener("keydown", close);
    return () => window.removeEventListener("keydown", close);
  }, [onClose]);

  return (
    <aside className="details" ref={panel} tabIndex={-1} aria-label={label}>
      <button type="button" className="close" onClick={onClose}>
        {closeLabel}
      </button>
      {children}
    </aside>
  );
}
