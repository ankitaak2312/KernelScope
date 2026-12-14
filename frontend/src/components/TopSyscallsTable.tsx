import type { SyscallRow } from "../services/api";

export default function TopSyscallsTable({ rows }: { rows: SyscallRow[] }) {
  return (
    <div className="maps-wrap">
      <table>
        <thead>
          <tr>
            <th>Syscall</th>
            <th>Category</th>
            <th className="num">Calls</th>
            <th className="num">Mean (us)</th>
            <th className="num">Total (ms)</th>
            <th className="num">Failed</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.name}>
              <td>{r.name}</td>
              <td>{r.category}</td>
              <td className="num">{r.count}</td>
              <td className="num">{(r.mean_time * 1e6).toFixed(0)}</td>
              <td className="num">{(r.total_time * 1e3).toFixed(1)}</td>
              <td className="num">{r.failures}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
