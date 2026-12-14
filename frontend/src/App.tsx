import { useEffect, useState } from "react";
import Explorer from "./pages/Explorer";
import { fetchHealth } from "./services/health";
import type { Health } from "./services/health";

// The mark: the top half of the ring is solid (measured), the bottom half is
// dashed (suspected). The same rule is used for findings and charts.
function Mark() {
  return (
    <svg viewBox="0 0 24 24" aria-hidden="true">
      <path d="M3 12a9 9 0 0 1 18 0" fill="none" stroke="var(--accent)" strokeWidth="2.6" />
      <path
        d="M21 12a9 9 0 0 1-18 0"
        fill="none"
        stroke="var(--accent)"
        strokeWidth="2.6"
        strokeDasharray="3.4 2.9"
      />
      <circle cx="12" cy="12" r="2.8" fill="var(--accent)" />
    </svg>
  );
}

export default function App() {
  const [health, setHealth] = useState<Health>({ online: true, user: null });

  useEffect(() => {
    let alive = true;
    const check = async () => {
      const h = await fetchHealth();
      if (alive) setHealth(h);
    };
    check();
    const timer = window.setInterval(check, 5000);
    return () => {
      alive = false;
      window.clearInterval(timer);
    };
  }, []);

  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">
          <Mark />
          KernelScope
        </div>
        <div className="backend" role="status">
          <span className={`dot ${health.online ? "" : "off"}`} />
          {health.online
            ? `Backend connected${health.user ? ` as ${health.user}` : ""}`
            : "Backend not reachable"}
        </div>
      </header>
      <Explorer user={health.user} />
    </div>
  );
}
