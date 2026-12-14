import type { TraceFile } from "../services/api";

export default function FilesTable({ files }: { files: TraceFile[] }) {
  return (
    <div className="maps-wrap">
      <table>
        <thead>
          <tr>
            <th>Path</th>
            <th className="num">Opened</th>
            <th className="num">Failed</th>
          </tr>
        </thead>
        <tbody>
          {files.map((f) => (
            <tr key={f.path}>
              <td>{f.path}</td>
              <td className="num">{f.ok}</td>
              <td className="num">{f.failed}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
