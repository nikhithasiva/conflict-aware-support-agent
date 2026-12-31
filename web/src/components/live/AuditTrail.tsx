import type { AuditEntry } from "../../lib/liveApi";

export function AuditTrail({ entries }: { entries: AuditEntry[] }) {
  return (
    <section className="panel" aria-labelledby="audit-heading">
      <h2 id="audit-heading">Audit trail</h2>
      {entries.length === 0 ? (
        <p className="empty">No calls have been made on this ticket.</p>
      ) : (
        <div className="table-wrap">
          <table className="compact" aria-labelledby="audit-heading">
            <thead>
              <tr>
                <th scope="col">Time (UTC)</th>
                <th scope="col">Who</th>
                <th scope="col">Call</th>
                <th scope="col">Result</th>
              </tr>
            </thead>
            <tbody>
              {entries.map((entry) => (
                <tr key={entry.id}>
                  <td>{entry.created_at.replace("T", " ").replace("Z", "")}</td>
                  <td>{entry.role}</td>
                  <td>{entry.tool}</td>
                  <td className={entry.result_status === "ok" ? undefined : "fail"}>
                    {entry.result_status}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
