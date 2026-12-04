import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import "@fontsource/unbounded/700.css";
import "@fontsource/jetbrains-mono/400.css";
import "@fontsource/jetbrains-mono/600.css";
import "@fontsource-variable/space-grotesk";
import "leaflet/dist/leaflet.css";
import "./styles.css";

import App from "./App";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);