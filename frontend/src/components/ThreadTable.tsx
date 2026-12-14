import type { ThreadRow } from "../services/api";

export default function ThreadTable({ rows }: { rows: ThreadRow[] }) {
  return (
    <div className="maps-wrap">
      <table>
        <thead>
          <tr>
            <th>Thread</th>
            <th>Name</th>
            <th>State</th>
            <th>Waiting on</th>
            <th className="num">CPU %</th>
            <th className="num">Blocked (s)</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((t) => (
            <tr key={t.tid} className={!t.is_main && t.blocked_for >= 10 && t.wait_kind === "futex" ? "flag" : ""}>
              <td>
                {t.tid}
                {t.is_main ? " (main)" : ""}
              </td>
              <td>{t.name}</td>
              <td>{t.state_label}</td>
              <td>{t.wait_kind === "none" ? "-" : `${t.wait_kind} ${t.wchan}`}</td>
              <td className="num">{t.cpu_percent}</td>
              <td className="num">{t.blocked_for}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
