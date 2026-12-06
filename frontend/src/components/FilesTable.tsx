import type { TraceFile } from "../services/api";

export default function FilesTable({ files }: { files: TraceFile[] }) {
  return (
    <div className="maps-wrap">
      <table>
        <thead>
          <tr>
            <th>Path</th>
            <th>Opened</th>
            <th>Failed</th>
          </tr>
        </thead>
        <tbody>
          {files.map((f) => (
            <tr key={f.path}>
              <td>{f.path}</td>
              <td>{f.ok}</td>
              <td>{f.failed}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}