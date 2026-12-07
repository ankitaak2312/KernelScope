import { useState } from "react";
import { errorText, getReport } from "../services/api";

// Downloads the investigation report as Markdown or JSON. The report is built
// by the backend, so it works for running and finished investigations.

function save(text: string, name: string, type: string) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

export default function ReportButton({ id }: { id: number | null }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const download = async (format: "markdown" | "json") => {
    if (id === null) return;
    setBusy(true);
    setError("");
    try {
      const text = await getReport(id, format);
      if (format === "markdown") {
        save(text, `investigation-${id}.md`, "text/markdown");
      } else {
        save(JSON.stringify(JSON.parse(text), null, 2), `investigation-${id}.json`, "application/json");
      }
    } catch (e) {
      setError(errorText(e));
    }
    setBusy(false);
  };

  return (
    <span className="report-buttons">
      <button onClick={() => download("markdown")} disabled={id === null || busy}>
        Download report (.md)
      </button>
      <button onClick={() => download("json")} disabled={id === null || busy}>
        JSON
      </button>
      {error && <span className="error"> {error}</span>}
    </span>
  );
}
