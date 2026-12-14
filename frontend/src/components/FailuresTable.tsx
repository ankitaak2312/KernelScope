import type { FailureRow, RepeatedRow } from "../services/api";

interface Props {
  failures: FailureRow[];
  repeated: RepeatedRow[];
}

export default function FailuresTable({ failures, repeated }: Props) {
  const flagged = repeated.filter((r) => !r.benign);
  return (
    <div>
      {flagged.length > 0 && (
        <div className="banner">
          <strong>Repeated failing calls</strong>
          {flagged.slice(0, 5).map((r) => (
            <p key={`${r.name}-${r.errno}-${r.target}`}>
              {r.name} {r.errno} {r.target} failed {r.total} times
            </p>
          ))}
        </div>
      )}
      <div className="maps-wrap">
        <table>
          <thead>
            <tr>
              <th>Syscall</th>
              <th>Error</th>
              <th>Target</th>
              <th className="num">Count</th>
              <th>Note</th>
            </tr>
          </thead>
          <tbody>
            {failures.map((f) => (
              <tr key={`${f.name}-${f.errno}-${f.target}`}>
                <td>{f.name}</td>
                <td>{f.errno}</td>
                <td>{f.target || "-"}</td>
                <td className="num">{f.count}</td>
                <td>{f.benign ? "routine" : ""}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
