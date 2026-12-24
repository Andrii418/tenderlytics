import "@fontsource/ibm-plex-sans/400.css";
import "@fontsource/ibm-plex-sans/500.css";
import "@fontsource/ibm-plex-sans/600.css";
import "@fontsource/ibm-plex-sans/700.css";
import "./style.css";
import { StrictMode, useState } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import { language, setLanguage } from "./text";

function Page() {
  const [shown, setShown] = useState(language);
  const change = () => {
    setLanguage(shown === "pl" ? "en" : "pl");
    setShown(language);
  };
  return <App key={shown} onLanguage={change} />;
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <Page />
  </StrictMode>,
);
