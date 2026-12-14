import { formatBytes } from "../services/api";
import type { Mapping } from "../services/api";

export default function MappingsTable({ maps }: { maps: Mapping[] }) {
  const rows = [...maps].sort((a, b) => b.size - a.size).slice(0, 30);
  return (
    <div className="maps-wrap">
      <table>
        <thead>
          <tr>
            <th>Kind</th>
            <th>Perms</th>
            <th className="num">Size</th>
            <th>Address</th>
            <th>Path</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((m) => (
            <tr key={m.start}>
              <td>{m.kind}</td>
              <td>{m.perms}</td>
              <td className="num">{formatBytes(m.size)}</td>
              <td>{m.start.toString(16)}</td>
              <td>{m.path || "-"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
