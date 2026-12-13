import { useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api, qs } from "../../api";
import { ROLES, useAuth } from "../../auth";
import { Badge, Empty, ErrorBox, Field, fmtDate, Loading, Notice, useLoad } from "../../ui";

const ALL_ROLES = Object.values(ROLES);

// FR-1.2 and FR-1.4
export default function Users() {
  const { user: me } = useAuth();
  const [params, setParams] = useSearchParams();
  const status = params.get("status") || "";
  const { data, error, loading, reload } = useLoad(() => api(`/users${qs({ status_filter: status })}`), [status]);
  const [actionError, setActionError] = useState(null);
  const [msg, setMsg] = useState("");
  const [showNew, setShowNew] = useState(false);

  const update = async (u, change, label) => {
    setActionError(null);
    try {
      await api(`/users/${u.id}`, { method: "PATCH", body: change });
      setMsg(`${u.full_name}: ${label}`);
      reload();
    } catch (e) { setActionError(e); }
  };

  return (
    <section>
      <div className="pagehead">
        <h1>Users</h1>
        <button className="btn" onClick={() => setShowNew(!showNew)}>{showNew ? "Close" : "Add user"}</button>
      </div>
      {showNew && <NewUser onDone={() => { setShowNew(false); reload(); }} />}
      <div className="filters">
        {["", "Pending", "Active", "Suspended"].map((s) => (
          <button key={s} className={`chip ${status === s ? "on" : ""}`} onClick={() => setParams(s ? { status: s } : {})}>
            {s || "All"}
          </button>
        ))}
      </div>
      <Notice>{msg}</Notice>
      <ErrorBox error={error || actionError} />
      <Loading loading={loading} />
      <Empty show={data?.length === 0}>No users.</Empty>
      {data?.length > 0 && (
        <div className="table-wrap">
          <table className="table">
            <thead><tr><th>Name</th><th>Organisation</th><th>Role</th><th>Status</th><th>Joined</th><th>Actions</th></tr></thead>
            <tbody>
              {data.map((u) => (
                <tr key={u.id}>
                  <td><b>{u.full_name}</b><br /><small className="muted">{u.email}</small></td>
                  <td>{u.organization || "-"}</td>
                  <td>
                    <select aria-label={`Role for ${u.full_name}`} value={u.role} disabled={u.id === me.id}
                            onChange={(e) => update(u, { role: e.target.value }, `role changed to ${e.target.value}`)}>
                      {ALL_ROLES.map((r) => <option key={r}>{r}</option>)}
                    </select>
                  </td>
                  <td><Badge>{u.status}</Badge></td>
                  <td>{fmtDate(u.created_at)}</td>
                  <td className="actions">
                    {u.status !== "Active" && (
                      <button className="btn sm" onClick={() => update(u, { status: "Active" }, "approved")}>
                        {u.status === "Pending" ? "Approve" : "Reactivate"}
                      </button>
                    )}
                    {u.status === "Active" && u.id !== me.id && (
                      <button className="btn sm danger" onClick={() => update(u, { status: "Suspended" }, "suspended")}>Suspend</button>
                    )}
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

function NewUser({ onDone }) {
  const [f, setF] = useState({ email: "", password: "", full_name: "", organization: "", role: ROLES.TECH });
  const [error, setError] = useState(null);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const submit = async (e) => {
    e.preventDefault();
    try { await api("/users", { method: "POST", body: f }); onDone(); } catch (err) { setError(err); }
  };
  return (
    <form className="card form-grid" onSubmit={submit}>
      <ErrorBox error={error} />
      <Field label="Full name"><input required value={f.full_name} onChange={set("full_name")} /></Field>
      <Field label="Email"><input type="email" required value={f.email} onChange={set("email")} /></Field>
      <Field label="Temporary password" hint="At least 8 characters">
        <input type="password" required minLength={8} autoComplete="new-password" value={f.password} onChange={set("password")} />
      </Field>
      <Field label="Role">
        <select value={f.role} onChange={set("role")}>{ALL_ROLES.map((r) => <option key={r}>{r}</option>)}</select>
      </Field>
      <Field label="Organisation"><input value={f.organization} onChange={set("organization")} /></Field>
      <div className="form-actions"><button className="btn">Create active account</button></div>
    </form>
  );
}
