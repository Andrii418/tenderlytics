import { useEffect, useState } from "react";
import { load, store } from "./storage";

const KEY = "company";

export function useCompany() {
  const [text, setText] = useState(() => load(KEY) ?? "");
  useEffect(() => store(KEY, text), [text]);
  return [text, setText] as const;
}
