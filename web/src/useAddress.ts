import { useCallback, useEffect, useState } from "react";
import type { Filters, Sort, View } from "./types";

export const NO_FILTERS: Filters = {
  q: "",
  industry: "",
  province: "",
  kind: "",
  source: "",
  min_chance: "",
  sort: "newest",
  page: 1,
};

interface Address {
  view: View;
  filters: Filters;
  tender: string | null;
  buyer: number | null;
}

function read(): Address {
  const query = new URLSearchParams(window.location.search);
  const sort = query.get("sort");
  const view = query.get("view");
  return {
    view: view === "company" || view === "saved" ? view : "all",
    filters: {
      q: query.get("q") ?? "",
      industry: query.get("industry") ?? "",
      province: query.get("province") ?? "",
      kind: query.get("kind") ?? "",
      source: query.get("source") ?? "",
      min_chance: query.get("min_chance") ?? "",
      sort: (["chance", "deadline", "newest"].includes(sort ?? "") ? sort : "newest") as Sort,
      page: Math.max(1, Number.parseInt(query.get("page") ?? "1", 10) || 1),
    },
    tender: query.get("tender"),
    buyer: Number.parseInt(query.get("buyer") ?? "", 10) || null,
  };
}

function write({ view, filters, tender, buyer }: Address): string {
  const query = new URLSearchParams();
  if (view !== "all") query.set("view", view);
  for (const [name, value] of Object.entries(filters)) {
    if (value !== NO_FILTERS[name as keyof Filters]) query.set(name, String(value));
  }
  if (tender) query.set("tender", tender);
  if (buyer) query.set("buyer", String(buyer));
  return query.size ? `?${query}` : window.location.pathname;
}

export function useAddress() {
  const [address, setAddress] = useState(read);

  useEffect(() => {
    const update = () => setAddress(read());
    window.addEventListener("popstate", update);
    return () => window.removeEventListener("popstate", update);
  }, []);

  const filter = useCallback((change: Partial<Filters>) => {
    const now = read();
    const next = { view: now.view, filters: { ...now.filters, page: 1, ...change }, tender: null, buyer: null };
    window.history.replaceState(null, "", write(next));
    setAddress(next);
  }, []);

  const go = useCallback((change: Partial<Address>) => {
    const next = { ...read(), ...change };
    window.history.pushState(null, "", write(next));
    setAddress(next);
  }, []);
  const open = useCallback((tender: string | null) => go({ tender, buyer: null }), [go]);
  const openBuyer = useCallback((buyer: number | null) => go({ buyer }), [go]);
  const show = useCallback((view: View) => go({ view, tender: null, buyer: null }), [go]);

  return { ...address, filter, open, openBuyer, show };
}
