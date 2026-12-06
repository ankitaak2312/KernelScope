import type { SyscallRow } from "../services/api";

export default function TopSyscallsTable({ rows }: { rows: SyscallRow[] }) {
  return (
    <div className="maps-wrap">
      <table>
        <thead>
          <tr>
            <th>Syscall</th>
            <th>Category</th>
            <th>Calls</th>
            <th>Mean (us)</th>
            <th>Total (ms)</th>
            <th>Failed</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.name}>
              <td>{r.name}</td>
              <td>{r.category}</td>
              <td>{r.count}</td>
              <td>{(r.mean_time * 1e6).toFixed(0)}</td>
              <td>{(r.total_time * 1e3).toFixed(1)}</td>
              <td>{r.failures}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}