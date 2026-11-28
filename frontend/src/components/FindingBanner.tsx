import type { Finding } from "../services/api";

export default function FindingBanner({ finding }: { finding: Finding | null }) {
  if (!finding) return null;
  const ev = finding.evidence;
  const text =
    finding.status === "suspicious"
      ? "Suspicious memory growth"
      : finding.status === "normal"
      ? "Memory looks normal"
      : "Collecting data...";
  return (
    <div className={`banner ${finding.status}`}>
      <strong>{text}</strong>
      {finding.status !== "insufficient_data" && (
        <p>
          slope {String(ev.slope_mb_s)} MB/s, grew {String(ev.growth_mb)} MB in{" "}
          {String(ev.duration_s)} s ({String(ev.start_rss_mb)} to{" "}
          {String(ev.end_rss_mb)} MB). {finding.note}
        </p>
      )}
    </div>
  );
}