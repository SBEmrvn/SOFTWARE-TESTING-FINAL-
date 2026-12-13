import { useState } from "react";
import { api } from "../../api";
import { Badge, Empty, ErrorBox, Field, fmtDate, Loading, money, Notice, useLoad } from "../../ui";

const blank = { mineral_type: "", quantity_tonnes: "", grade_percent: "", location: "", price_usd_per_tonne: "", description: "", report_id: "" };

// FR-7.1, FR-7.2
export default function MyListings() {
  const listings = useLoad(() => api("/listings/mine"));
  const reports = useLoad(() => api("/reports"));
  const [editing, setEditing] = useState(null); // null | "new" | listing
  const [error, setError] = useState(null);
  const [msg, setMsg] = useState("");
  const validReports = (reports.data || []).filter((r) => !r.revoked);

  const act = async (fn, okMsg) => {
    setError(null); setMsg("");
    try { await fn(); setMsg(okMsg); listings.reload(); } catch (e) { setError(e); }
  };

  return (
    <section>
      <div className="pagehead">
        <h1>My listings</h1>
        <button className="btn" onClick={() => setEditing(editing ? null : "new")}>{editing ? "Close" : "New listing"}</button>
      </div>
      {editing && (
        <ListingForm initial={editing === "new" ? blank : editing} reports={validReports}
                     onSaved={(m) => { setEditing(null); setMsg(m); listings.reload(); }} />
      )}
      <Notice>{msg}</Notice>
      <ErrorBox error={error || listings.error} />
      <Loading loading={listings.loading} />
      <Empty show={listings.data?.length === 0}>No listings yet. A listing can be published once it is linked to an approved analysis report.</Empty>
      <div className="cards">
        {listings.data?.map((l) => (
          <article key={l.id} className="card listing">
            <div className="pagehead"><h2>{l.mineral_type}</h2><Badge>{l.status}</Badge></div>
            <p className="price">{money(l.price_usd_per_tonne)} <small>/ tonne</small></p>
            <dl className="kv">
              <dt>Quantity</dt><dd>{l.quantity_tonnes} t</dd>
              <dt>Grade</dt><dd>{l.grade_percent}%</dd>
              <dt>Location</dt><dd>{l.location}</dd>
              <dt>Report</dt><dd>{l.report_number || <span className="warn-text">Not linked</span>}</dd>
              {l.published_at && <><dt>Published</dt><dd>{fmtDate(l.published_at)}</dd></>}
            </dl>
            <div className="row">
              <button className="btn ghost sm" onClick={() => setEditing({ ...l, report_id: l.report_id ?? "", description: l.description ?? "" })}>Edit</button>
              {l.status !== "Published" && (
                <button className="btn sm" disabled={!l.report_id} title={l.report_id ? "" : "Link an approved report first"}
                        onClick={() => act(() => api(`/listings/${l.id}/publish`, { method: "POST" }), "Listing published.")}>Publish</button>
              )}
              {l.status === "Published" && (
                <button className="btn sm ghost" onClick={() => act(() => api(`/listings/${l.id}/withdraw`, { method: "POST" }), "Listing withdrawn.")}>Withdraw</button>
              )}
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}

function ListingForm({ initial, reports, onSaved }) {
  const [f, setF] = useState(initial);
  const [error, setError] = useState(null);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  const pickReport = (e) => {
    const r = reports.find((x) => String(x.id) === e.target.value);
    setF({ ...f, report_id: e.target.value, mineral_type: f.mineral_type || (r?.final_mineral ?? "") });
  };

  const submit = async (e) => {
    e.preventDefault();
    setError(null);
    const body = {
      mineral_type: f.mineral_type, location: f.location, description: f.description || null,
      quantity_tonnes: Number(f.quantity_tonnes), grade_percent: Number(f.grade_percent),
      price_usd_per_tonne: Number(f.price_usd_per_tonne), report_id: f.report_id ? Number(f.report_id) : null,
    };
    try {
      if (f.id) await api(`/listings/${f.id}`, { method: "PUT", body });
      else await api("/listings", { method: "POST", body });
      onSaved(f.id ? "Listing updated." : "Listing saved as a draft.");
    } catch (err) { setError(err); }
  };

  return (
    <form className="card form-grid" onSubmit={submit}>
      <h2 className="span">{f.id ? "Edit listing" : "New listing"}</h2>
      <ErrorBox error={error} />
      <Field label="Approved analysis report" hint="Required to publish">
        <select value={f.report_id} onChange={pickReport}>
          <option value="">None yet</option>
          {reports.map((r) => <option key={r.id} value={r.id}>{r.report_number} · {r.final_mineral}</option>)}
        </select>
      </Field>
      <Field label="Mineral type"><input required minLength={2} value={f.mineral_type} onChange={set("mineral_type")} /></Field>
      <Field label="Quantity (tonnes)"><input type="number" required min="0.001" step="any" value={f.quantity_tonnes} onChange={set("quantity_tonnes")} /></Field>
      <Field label="Grade (%)"><input type="number" required min="0" max="100" step="any" value={f.grade_percent} onChange={set("grade_percent")} /></Field>
      <Field label="Location"><input required minLength={2} value={f.location} onChange={set("location")} /></Field>
      <Field label="Price (USD per tonne)"><input type="number" required min="0.01" step="any" value={f.price_usd_per_tonne} onChange={set("price_usd_per_tonne")} /></Field>
      <Field label="Description"><textarea rows={2} value={f.description} onChange={set("description")} /></Field>
      <div className="form-actions"><button className="btn">Save</button></div>
    </form>
  );
}
