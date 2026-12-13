import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api, qs } from "../../api";
import { ROLES, useAuth } from "../../auth";
import { Badge, Empty, ErrorBox, Field, fmtDate, Loading, useLoad } from "../../ui";

const STATUSES = ["", "Received", "Analysed", "Under Review", "Approved", "Rejected"];
const SAMPLE_TYPES = ["Ore concentrate", "Raw ore", "Tailings", "Rock chip", "Alluvial", "Other"];

// FR-2.1 to FR-2.3
export default function Samples() {
  const { user } = useAuth();
  const [params, setParams] = useSearchParams();
  const status = params.get("status") || "";
  const [search, setSearch] = useState("");
  const [term, setTerm] = useState("");
  const [showNew, setShowNew] = useState(false);
  const { data, error, loading } = useLoad(() => api(`/samples${qs({ status, search: term })}`), [status, term]);
  const isTech = user.role === ROLES.TECH;

  return (
    <section>
      <div className="pagehead">
        <h1>Samples</h1>
        {isTech && <button className="btn" onClick={() => setShowNew(!showNew)}>{showNew ? "Close" : "Register sample"}</button>}
      </div>
      {showNew && <NewSample />}
      <div className="filters">
        {STATUSES.map((s) => (
          <button key={s} className={`chip ${status === s ? "on" : ""}`} onClick={() => setParams(s ? { status: s } : {})}>
            {s || "All"}
          </button>
        ))}
        <form className="row grow" onSubmit={(e) => { e.preventDefault(); setTerm(search.trim()); }}>
          <input aria-label="Search samples" placeholder="Search by sample ID or client" value={search}
                 onChange={(e) => setSearch(e.target.value)} />
          <button className="btn ghost">Search</button>
        </form>
      </div>
      <ErrorBox error={error} />
      <Loading loading={loading} />
      <Empty show={data?.length === 0}>No samples found.</Empty>
      {data?.length > 0 && (
        <div className="table-wrap"><table className="table">
          <thead><tr><th>Sample ID</th><th>Client</th><th>Source</th><th>Type</th><th>Weight</th><th>Received</th><th>Status</th></tr></thead>
          <tbody>
            {data.map((s) => (
              <tr key={s.id}>
                <td><Link to={`/samples/${s.id}`}><b>{s.sample_code}</b></Link></td>
                <td>{s.client_name}</td>
                <td>{s.source_location}</td>
                <td>{s.sample_type}</td>
                <td className="num">{s.weight_kg} kg</td>
                <td>{fmtDate(s.date_received)}</td>
                <td><Badge>{s.status}</Badge></td>
              </tr>
            ))}
          </tbody>
        </table></div>
      )}
    </section>
  );
}

function NewSample() {
  const nav = useNavigate();
  const today = new Date().toISOString().slice(0, 10);
  const { data: companies } = useLoad(() => api("/companies"));
  const [f, setF] = useState({ client_name: "", client_company_id: "", source_location: "", date_received: today,
                               weight_kg: "", sample_type: SAMPLE_TYPES[0], notes: "" });
  const [error, setError] = useState(null);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  const pickCompany = (e) => {
    const id = e.target.value;
    const c = companies?.find((x) => String(x.id) === id);
    setF({ ...f, client_company_id: id, client_name: c ? c.organization || c.full_name : f.client_name });
  };

  const submit = async (e) => {
    e.preventDefault();
    setError(null);
    try {
      const body = { ...f, weight_kg: Number(f.weight_kg), client_company_id: f.client_company_id ? Number(f.client_company_id) : null };
      const s = await api("/samples", { method: "POST", body });
      nav(`/samples/${s.id}`);
    } catch (err) { setError(err); }
  };

  return (
    <form className="card form-grid" onSubmit={submit}>
      <h2 className="span">Register a sample</h2>
      <ErrorBox error={error} />
      <Field label="Client account" hint="Link to a Mining Company so they can see the approved report">
        <select value={f.client_company_id} onChange={pickCompany}>
          <option value="">Not on OreConnect</option>
          {companies?.map((c) => <option key={c.id} value={c.id}>{c.organization || c.full_name}</option>)}
        </select>
      </Field>
      <Field label="Client name"><input required minLength={2} value={f.client_name} onChange={set("client_name")} /></Field>
      <Field label="Source location" hint="Mine site, district or GPS reference">
        <input required minLength={2} value={f.source_location} onChange={set("source_location")} />
      </Field>
      <Field label="Date received"><input type="date" required max={today} value={f.date_received} onChange={set("date_received")} /></Field>
      <Field label="Weight (kg)"><input type="number" required min="0.001" step="any" value={f.weight_kg} onChange={set("weight_kg")} /></Field>
      <Field label="Sample type">
        <select value={f.sample_type} onChange={set("sample_type")}>{SAMPLE_TYPES.map((t) => <option key={t}>{t}</option>)}</select>
      </Field>
      <Field label="Notes"><textarea rows={2} value={f.notes} onChange={set("notes")} /></Field>
      <div className="form-actions"><button className="btn">Register and assign ID</button></div>
    </form>
  );
}
