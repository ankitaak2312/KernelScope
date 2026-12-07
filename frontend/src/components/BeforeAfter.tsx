import type { CompareResult } from "../services/api";

export default function BeforeAfter({ data }: { data: CompareResult }) {
  const t = (ts: number) => new Date(ts * 1000).toLocaleTimeString();
  return (
    <div>
      <p>
        Before: {t(data.before_ts)}. After: {t(data.after_ts)}.
      </p>
      {data.already_blocked ? (
        <p>
          The threads were already blocked when watching started, so there is no earlier
          state to compare. Start watching before the problem happens to see the change.
        </p>
      ) : data.changes.length === 0 ? (
        <p>No thread changed state between the two moments.</p>
      ) : (
        <div className="maps-wrap">
          <table>
            <thead>
              <tr>
                <th>TID</th>
                <th>Before</th>
                <th>After</th>
              </tr>
            </thead>
            <tbody>
              {data.changes.map((c) => (
                <tr key={c.tid}>
                  <td>{c.tid}</td>
                  <td>{c.before}</td>
                  <td>{c.after}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}