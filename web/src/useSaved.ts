import { useCallback, useEffect, useState } from "react";
import { load, store } from "./storage";
import type { Tender } from "./types";

const KEY = "saved";

export type Saved = Record<string, string | null>;

function read(): Saved {
  try {
    const found: unknown = JSON.parse(load(KEY) ?? "{}");
    return found && typeof found === "object" && !Array.isArray(found) ? (found as Saved) : {};
  } catch {
    return {};
  }
}

export function useSaved() {
  const [saved, setSaved] = useState(read);

  useEffect(() => {
    store(KEY, JSON.stringify(saved));
  }, [saved]);

  useEffect(() => {
    const update = (event: StorageEvent) => event.key === KEY && setSaved(read());
    window.addEventListener("storage", update);
    return () => window.removeEventListener("storage", update);
  }, []);

  const toggle = useCallback(({ id, deadline }: Pick<Tender, "id" | "deadline">) => {
    setSaved((now) => {
      const { [id]: known, ...rest } = now;
      return known === undefined ? { ...rest, [id]: deadline } : rest;
    });
  }, []);

  return { saved, toggle };
}
