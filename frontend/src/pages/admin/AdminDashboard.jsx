import { Link } from "react-router-dom";
import { api } from "../../api";
import { Badge, ErrorBox, fmtDateTime, Loading, useLoad } from "../../ui";

// FR-1.5
export default function AdminDashboard() {
  const { data, error, loading } = useLoad(() => api("/dashboard"));
  return (
    <section>
      <h1>Platform overview</h1>
      <ErrorBox error={error} />
      <Loading loading={loading} />
      {data && (
        <>
          <div className="tiles">
            <div className="tile"><span>Approved reports</span><b>{data.approved_reports}</b></div>
            <div className="tile"><span>Active listings</span><b>{data.active_listings}</b></div>
            <div className="tile"><span>Revoked reports</span><b>{data.revoked_reports}</b></div>
            <Link className="tile link" to="/admin/users?status=Pending">
              <span>Accounts waiting for approval</span><b>{data.pending_users}</b>
            </Link>
          </div>
          <div className="grid2">
            <div className="card">
              <h2>Samples by status</h2>
              <table className="table">
                <tbody>
                  {Object.entries(data.samples_by_status).map(([s, n]) => (
                    <tr key={s}><td><Badge>{s}</Badge></td><td className="num">{n}</td></tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="card">
              <h2>Devices</h2>
              {data.devices.length === 0 ? <p className="muted">No instruments registered. <Link to="/admin/devices">Register one</Link>.</p> : (
                <table className="table">
                  <thead><tr><th>Device</th><th>Status</th><th>Last data</th></tr></thead>
                  <tbody>
                    {data.devices.map((d) => (
                      <tr key={d.id}>
                        <td><b>{d.name}</b><br /><small className="muted">{d.device_id}</small></td>
                        <td><Badge>{d.active ? "Active" : "Suspended"}</Badge></td>
                        <td>{d.last_seen_at ? fmtDateTime(d.last_seen_at) : "Never"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          </div>
        </>
      )}
    </section>
  );
}
