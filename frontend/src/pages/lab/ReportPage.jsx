import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, openFile } from "../../api";
import { ROLES, useAuth } from "../../auth";
import { Badge, ErrorBox, Field, fmtDate, fmtDateTime, Loading, Notice, useLoad } from "../../ui";
import AIPanel from "./AIPanel";

export default function ReportPage() {
  const { id } = useParams();
  const { user } = useAuth();
  const { data: r, error, reload } = useLoad(() => api(`/reports/${id}`), [id]);
  const [msg, setMsg] = useState("");
  if (error) return <ErrorBox error={error} />;
  if (!r) return <Loading loading />;
  const isManager = user.role === ROLES.MANAGER;
  return (
    <section>
      <div className="pagehead">
        <h1>{r.report_number || `Report #${r.id}`} <Badge>{r.revoked ? "Revoked" : r.status}</Badge></h1>
        {r.report_number && <button className="btn" onClick={() => openFile(`/reports/${r.id}/pdf`)}>Open PDF</button>}
      </div>
      <Notice>{msg}</Notice>
      <ReportBody r={r} />
      {isManager && r.status === "Submitted" && <ReviewForm r={r} onDone={(m) => { setMsg(m); reload(); }} />}
      {isManager && r.status === "Approved" && !r.revoked && <RevokeForm r={r} onDone={(m) => { setMsg(m); reload(); }} />}
    </section>
  );
}

export function ReportBody({ r }) {
  const s = r.sample;
  return (
    <>
      {r.revoked && <div className="alert error">Revoked: {r.revoked_reason}</div>}
      <div className="grid2">
        <div className="card">
          <h2>Sample {(s.sample_code)}</h2>
          <dl className="kv">
            <dt>Client</dt><dd>{s.client_name}</dd>
            <dt>Source</dt><dd>{s.source_location}</dd>
            <dt>Type</dt><dd>{s.sample_type}</dd>
            <dt>Weight</dt><dd>{s.weight_kg} kg</dd>
            <dt>Received</dt><dd>{fmtDate(s.date_received)}</dd>
            <dt>Submitted</dt><dd>{fmtDateTime(r.submitted_at)}</dd>
            {r.technician_notes && <><dt>Technician notes</dt><dd>{r.technician_notes}</dd></>}
            {r.reviewed_at && <><dt>Reviewed</dt><dd>{fmtDateTime(r.reviewed_at)}</dd></>}
            {r.final_mineral && <><dt>Final mineral</dt><dd><b>{r.final_mineral}</b></dd></>}
            {r.review_comment && <><dt>Reviewer comment</dt><dd>{r.review_comment}</dd></>}
          </dl>
          {r.verification_url && <QR r={r} />}
        </div>
        <div className="card">
          <h2>XRF composition</h2>
          <table className="table compact">
            <thead><tr><th>Element</th><th className="num">Concentration</th><th>Unit</th></tr></thead>
            <tbody>{r.result_set.measurements.map((m) => (
              <tr key={m.element}><td>{m.element}</td><td className="num">{m.concentration}</td><td>{m.unit}</td></tr>))}
            </tbody>
          </table>
          <small className="muted">Source: {r.result_set.source}</small>
        </div>
      </div>
      <div className="card"><h2>AI-assisted classification</h2><AIPanel ai={r.ai_analysis} /></div>
    </>
  );
}

function QR({ r }) {
  const [src, setSrc] = useState(null);
  useEffect(() => {
    let url;
    api(`/reports/${r.id}/qr.png`, { raw: true }).then((res) => res.blob()).then((b) => { url = URL.createObjectURL(b); setSrc(url); }).catch(() => {});
    return () => url && URL.revokeObjectURL(url);
  }, [r.id]);
  return (
    <div className="qr">
      {src && <img src={src} alt={`QR code for ${r.report_number}`} width={120} height={120} />}
      <div><small className="muted">Anyone can check this report at</small><br />
        <Link to={`/verify/${r.report_number}`}>{r.verification_url}</Link></div>
    </div>
  );
}

// FR-6.1, FR-6.2, FR-4.5
function ReviewForm({ r, onDone }) {
  const [decision, setDecision] = useState("Accepted");
  const [mineral, setMineral] = useState("");
  const [comment, setComment] = useState("");
  const [error, setError] = useState(null);
  const { data: minerals } = useLoad(() => api("/minerals"));

  const send = async (approve) => {
    setError(null);
    if (!approve && !comment.trim()) { setError(new Error("Write a comment telling the technician what to fix.")); return; }
    try {
      const body = approve ? { approve, ai_decision: decision, final_mineral: decision === "Overridden" ? mineral : null, comment }
                           : { approve, comment };
      await api(`/reports/${r.id}/review`, { method: "POST", body });
      onDone(approve ? "Report approved. A report number and QR code were issued." : "Report rejected and returned to the technician.");
    } catch (e) { setError(e); }
  };

  return (
    <div className="card review">
      <h2>Your decision</h2>
      <ErrorBox error={error} />
      <fieldset>
        <legend>AI suggestion: <b>{r.ai_analysis.suggested_mineral}</b> ({r.ai_analysis.confidence.toFixed(1)}%)</legend>
        <label className="radio"><input type="radio" checked={decision === "Accepted"} onChange={() => setDecision("Accepted")} /> Accept the suggestion</label>
        <label className="radio"><input type="radio" checked={decision === "Overridden"} onChange={() => setDecision("Overridden")} /> Override with my classification</label>
        {decision === "Overridden" && (
          <Field label="Mineral classification">
            <input list="minerals" required value={mineral} onChange={(e) => setMineral(e.target.value)} />
            <datalist id="minerals">{minerals?.map((m) => <option key={m} value={m} />)}</datalist>
          </Field>
        )}
      </fieldset>
      <Field label="Comment" hint="Required when rejecting"><textarea rows={3} value={comment} onChange={(e) => setComment(e.target.value)} /></Field>
      <div className="row">
        <button className="btn" onClick={() => send(true)} disabled={decision === "Overridden" && !mineral.trim()}>Approve and issue report</button>
        <button className="btn danger" onClick={() => send(false)}>Reject and return</button>
      </div>
    </div>
  );
}

function RevokeForm({ r, onDone }) {
  const [reason, setReason] = useState("");
  const [open, setOpen] = useState(false);
  const [error, setError] = useState(null);
  const send = async (e) => {
    e.preventDefault();
    if (!confirm(`Revoke ${r.report_number}? The public verification page will show it as Revoked.`)) return;
    try { await api(`/reports/${r.id}/revoke`, { method: "POST", body: { reason } }); onDone("Report revoked."); } catch (err) { setError(err); }
  };
  if (!open) return <button className="btn ghost danger-text" onClick={() => setOpen(true)}>Revoke this report…</button>;
  return (
    <form className="card" onSubmit={send}>
      <ErrorBox error={error} />
      <Field label="Reason for revoking"><input required minLength={3} value={reason} onChange={(e) => setReason(e.target.value)} /></Field>
      <button className="btn danger">Revoke</button>
    </form>
  );
}
