import { Link, useSearchParams } from "react-router-dom";
import { api, qs } from "../../api";
import { ROLES, useAuth } from "../../auth";
import { Badge, Empty, ErrorBox, fmtDateTime, Loading, useLoad } from "../../ui";

export default function Reports() {
  const { user } = useAuth();
  const [params, setParams] = useSearchParams();
  const status = params.get("status") || "";
  const { data, error, loading } = useLoad(() => api(`/reports${qs({ status })}`), [status]);
  const isCompany = user.role === ROLES.COMPANY;
  const title = isCompany ? "My approved reports" : status === "Submitted" ? "Review queue" : "Analysis reports";

  return (
    <section>
      <h1>{title}</h1>
      {!isCompany && (
        <div className="filters">
          {["", "Submitted", "Approved", "Rejected"].map((s) => (
            <button key={s} className={`chip ${status === s ? "on" : ""}`} onClick={() => setParams(s ? { status: s } : {})}>
              {s || "All"}
            </button>
          ))}
        </div>
      )}
      <ErrorBox error={error} />
      <Loading loading={loading} />
      <Empty show={data?.length === 0}>
        {status === "Submitted" ? "Nothing waiting for review." : isCompany ? "No approved reports for your samples yet." : "No reports."}
      </Empty>
      {data?.length > 0 && (
        <div className="table-wrap"><table className="table">
          <thead><tr><th>Report</th><th>Mineral</th><th>Submitted</th><th>Reviewed</th><th>Status</th></tr></thead>
          <tbody>{data.map((r) => (
            <tr key={r.id}>
              <td><Link to={`/reports/${r.id}`}><b>{r.report_number || `Draft #${r.id}`}</b></Link></td>
              <td>{r.final_mineral || "-"}</td>
              <td>{fmtDateTime(r.submitted_at)}</td>
              <td>{fmtDateTime(r.reviewed_at)}</td>
              <td><Badge>{r.revoked ? "Revoked" : r.status}</Badge></td>
            </tr>))}
          </tbody>
        </table></div>
      )}
    </section>
  );
}
