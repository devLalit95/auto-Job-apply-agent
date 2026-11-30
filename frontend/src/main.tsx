import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

export function App() {
  return (
    <main>
      <h1>JobApply AI</h1>
      <p>Foundation application</p>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);

