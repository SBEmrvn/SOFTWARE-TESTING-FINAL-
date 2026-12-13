import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, openFile } from "../../api";
import { ROLES, useAuth } from "../../auth";
import { Badge, ErrorBox, Field, fmtDate, fmtDateTime, Loading, Notice, useLoad } from "../../ui";
import AIPanel from "./AIPanel";

const EDITABLE = ["Received", "Analysed", "Rejected"];

export default function SampleDetail() {
  const { id } = useParams();
  const { user } = useAuth();
  const isTech = user.role === ROLES.TECH;
  const sample = useLoad(() => api(`/samples/${id}`), [id]);
  const xrf = useLoad(() => api(`/samples/${id}/xrf`), [id]);
  const ai = useLoad(() => api(`/samples/${id}/ai-analysis`), [id]);
  const reports = useLoad(() => api(`/reports?sample_id=${id}`), [id]);
  const [error, setError] = useState(null);
  const [msg, setMsg] = useState("");

  const refresh = () => Promise.all([sample.reload(), xrf.reload(), ai.reload(), reports.reload()]);
  const act = async (fn, okMsg) => {
    setError(null); setMsg("");
    try { await fn(); setMsg(okMsg); await refresh(); return true; } catch (e) { setError(e); window.scrollTo(0, 0); return false; }
  };

  const s = sample.data;
  if (sample.error) return <ErrorBox error={sample.error} />;
  if (!s) return <Loading loading />;

  const latestSet = xrf.data?.[xrf.data.length - 1];
  const latestAI = ai.data?.find((a) => a.result_set_id === latestSet?.id);
  const lastRejected = reports.data?.find((r) => r.status === "Rejected");
  const canEdit = isTech && EDITABLE.includes(s.status);

  return (
    <section>
      <p><Link to="/samples">← Samples</Link></p>
      <div className="pagehead">
        <h1>{s.sample_code} <Badge>{s.status}</Badge></h1>
      </div>
      <Notice>{msg}</Notice>
      <ErrorBox error={error} />
      {s.status === "Rejected" && lastRejected && (
        <div className="alert warn"><strong>Returned by the Lab Manager:</strong> {lastRejected.review_comment}
          <br /><small>Add corrected XRF results, run AI analysis again, then resubmit.</small></div>
      )}

      <div className="grid2">
        <div className="card">
          <h2>Sample</h2>
          <dl className="kv">
            <dt>Client</dt><dd>{s.client_name}</dd>
            <dt>Source</dt><dd>{s.source_location}</dd>
            <dt>Type</dt><dd>{s.sample_type}</dd>
            <dt>Weight</dt><dd>{s.weight_kg} kg</dd>
            <dt>Received</dt><dd>{fmtDate(s.date_received)}</dd>
            {s.notes && <><dt>Notes</dt><dd>{s.notes}</dd></>}
          </dl>
          <StatusSteps status={s.status} />
        </div>

        <div className="card">
          <h2>XRF results</h2>
          {!latestSet && <p className="muted">No results yet.</p>}
          {latestSet && <ResultSet rs={latestSet} />}
          {xrf.data?.length > 1 && <details><summary>{xrf.data.length - 1} earlier result set(s)</summary>
            {xrf.data.slice(0, -1).reverse().map((rs) => <ResultSet key={rs.id} rs={rs} />)}</details>}
        </div>
      </div>

      {canEdit && (
        <div className="grid2">
          <ManualEntry onSave={(rows) => act(() => api(`/samples/${id}/xrf`, { method: "POST", body: { measurements: rows } }), "XRF results saved.")} />
          <FileImport onImport={(file) => {
            const form = new FormData();
            form.append("file", file);
            return act(() => api(`/samples/${id}/xrf/import`, { method: "POST", form }), `Imported ${file.name}.`);
          }} />
        </div>
      )}

      <div className="card">
        <div className="pagehead">
          <h2>AI-assisted analysis</h2>
          {isTech && s.status === "Analysed" && (
            <button className="btn" onClick={() => act(() => api(`/samples/${id}/ai-analysis`, { method: "POST" }), "AI analysis complete.")}>
              {latestAI ? "Run again" : "Run AI analysis"}
            </button>
          )}
        </div>
        {latestAI ? <AIPanel ai={latestAI} /> : <p className="muted">Run AI analysis after the XRF results are saved.</p>}
      </div>

      {isTech && s.status === "Analysed" && (
        <SubmitBox disabled={!latestAI}
                   onSubmit={(notes) => act(() => api(`/samples/${id}/reports`, { method: "POST", body: { technician_notes: notes } }),
                                            "Submitted to the Lab Manager for review.")} />
      )}

      {reports.data?.length > 0 && (
        <div className="card">
          <h2>Report history</h2>
          {/* DEF-04: scroll inside the card on narrow screens instead of widening the whole page */}
          <div className="table-wrap">
          <table className="table">
            <thead><tr><th>Submitted</th><th>Status</th><th>Report number</th><th>Comment</th></tr></thead>
            <tbody>{reports.data.map((r) => (
              <tr key={r.id}>
                <td>{fmtDateTime(r.submitted_at)}</td>
                <td><Badge>{r.revoked ? "Revoked" : r.status}</Badge></td>
                <td>{r.report_number ? <Link to={`/reports/${r.id}`}>{r.report_number}</Link> :
                  user.role === ROLES.MANAGER && r.status === "Submitted" ? <Link to={`/reports/${r.id}`}>Review</Link> : "-"}</td>
                <td>{r.review_comment || "-"}</td>
              </tr>))}
            </tbody>
          </table>
          </div>
        </div>
      )}
    </section>
  );
}

function StatusSteps({ status }) {
  const steps = ["Received", "Analysed", "Under Review", status === "Rejected" ? "Rejected" : "Approved"];
  const at = steps.indexOf(status);
  return (
    <ol className="steps">
      {steps.map((st, i) => <li key={st} className={i < at ? "done" : i === at ? `now ${st.toLowerCase()}` : ""}>{st}</li>)}
    </ol>
  );
}

function ResultSet({ rs }) {
  return (
    <div className="resultset">
      <small className="muted">{rs.source}{rs.file_name ? ` · ${rs.file_name}` : ""} · {fmtDateTime(rs.created_at)}</small>
      <table className="table compact">
        <thead><tr><th>Element</th><th className="num">Concentration</th><th>Unit</th></tr></thead>
        <tbody>{rs.measurements.map((m) => <tr key={m.element}><td>{m.element}</td><td className="num">{m.concentration}</td><td>{m.unit}</td></tr>)}</tbody>
      </table>
    </div>
  );
}

const blankRow = () => ({ element: "", concentration: "", unit: "%" });

function ManualEntry({ onSave }) {
  const [rows, setRows] = useState([blankRow(), blankRow(), blankRow()]);
  const set = (i, k, v) => setRows(rows.map((r, j) => (j === i ? { ...r, [k]: v } : r)));
  const submit = (e) => {
    e.preventDefault();
    const filled = rows.filter((r) => r.element || r.concentration !== "");
    onSave(filled).then((ok) => ok && setRows([blankRow(), blankRow(), blankRow()]));
  };
  return (
    <form className="card" onSubmit={submit}>
      <h2>Enter results manually</h2>
      <p className="hint">Element symbol (e.g. Sn), a non-negative number, and % or ppm. Every field is checked before saving.</p>
      <table className="table compact entry">
        <thead><tr><th>Element</th><th>Concentration</th><th>Unit</th><th></th></tr></thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              <td><input aria-label={`Element ${i + 1}`} value={r.element} maxLength={3} onChange={(e) => set(i, "element", e.target.value)} /></td>
              <td><input aria-label={`Concentration ${i + 1}`} inputMode="decimal" value={r.concentration} onChange={(e) => set(i, "concentration", e.target.value)} /></td>
              <td><select aria-label={`Unit ${i + 1}`} value={r.unit} onChange={(e) => set(i, "unit", e.target.value)}><option>%</option><option>ppm</option></select></td>
              <td><button type="button" className="btn sm ghost" aria-label="Remove row" onClick={() => setRows(rows.filter((_, j) => j !== i))}>✕</button></td>
            </tr>
          ))}
        </tbody>
      </table>
      <div className="row">
        <button type="button" className="btn ghost" onClick={() => setRows([...rows, blankRow()])}>Add row</button>
        <button className="btn">Save results</button>
      </div>
    </form>
  );
}

function FileImport({ onImport }) {
  const [file, setFile] = useState(null);
  return (
    <form className="card" onSubmit={(e) => { e.preventDefault(); if (file) onImport(file); }}>
      <h2>Import from file</h2>
      <p className="hint">CSV or Excel (.xlsx) with the columns <code>element, concentration, unit</code>.</p>
      <Field label="XRF export file">
        <input type="file" accept=".csv,.xlsx" onChange={(e) => setFile(e.target.files[0] || null)} />
      </Field>
      <div className="row">
        <button type="button" className="btn ghost" onClick={() => openFile("/xrf/template.csv")}>Download template</button>
        <button className="btn" disabled={!file}>Import</button>
      </div>
    </form>
  );
}

function SubmitBox({ disabled, onSubmit }) {
  const [notes, setNotes] = useState("");
  return (
    <form className="card" onSubmit={(e) => { e.preventDefault(); onSubmit(notes); }}>
      <h2>Submit for review</h2>
      <Field label="Notes for the Lab Manager (optional)"><textarea rows={2} value={notes} onChange={(e) => setNotes(e.target.value)} /></Field>
      <button className="btn" disabled={disabled}>Submit report</button>
      {disabled && <p className="hint">Run AI analysis on the latest results first.</p>}
    </form>
  );
}
