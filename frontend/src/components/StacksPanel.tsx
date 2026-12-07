import type { StacksResult } from "../services/api";

export default function StacksPanel({ data }: { data: StacksResult }) {
  if (!data.supported) {
    return <p className="error">Stack traces unavailable: {data.reason}</p>;
  }
  return (
    <div>
      {data.threads.map((t) => (
        <div key={t.num}>
          <strong>Thread {t.tid ?? t.num}</strong>
          <pre className="stack">{t.frames.slice(0, 8).join("\n")}</pre>
        </div>
      ))}
    </div>
  );
}