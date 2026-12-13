import { useState } from "react";
import { api } from "../../api";
import { Badge, Empty, ErrorBox, Field, fmtDateTime, Loading, useLoad } from "../../ui";

// FR-5.1
export default function Devices() {
  const { data, error, loading, reload } = useLoad(() => api("/devices"));
  const [f, setF] = useState({ device_id: "", name: "", model: "", laboratory: "" });
  const [formError, setFormError] = useState(null);
  const [secret, setSecret] = useState(null);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  const register = async (e) => {
    e.preventDefault();
    setFormError(null);
    try {
      const d = await api("/devices", { method: "POST", body: f });
      setSecret(d);
      setF({ device_id: "", name: "", model: "", laboratory: "" });
      reload();
    } catch (err) { setFormError(err); }
  };
  const toggle = async (d) => {
    try { await api(`/devices/${d.id}`, { method: "PATCH", body: { active: !d.active } }); reload(); } catch (err) { setFormError(err); }
  };
  const rotate = async (d) => {
    if (!confirm(`Issue a new key for ${d.name}? The old key stops working immediately.`)) return;
    try { setSecret(await api(`/devices/${d.id}/rotate-key`, { method: "POST" })); } catch (err) { setFormError(err); }
  };

  return (
    <section>
      <h1>Laboratory instruments</h1>
      {secret && (
        <div className="alert warn">
          <strong>Key for {secret.device_id}. Copy it now; it is not shown again.</strong>
          <pre className="secret">{secret.device_key}</pre>
          <small>Send data with headers <code>X-Device-Id</code> and <code>X-Device-Key</code> to <code>/api/iot/ingest</code>,
            or publish to MQTT topic <code>oreconnect/devices/{secret.device_id}/results</code> with <code>device_key</code> in the payload.</small>
          <div><button className="btn sm ghost" onClick={() => setSecret(null)}>Done</button></div>
        </div>
      )}
      <form className="card form-grid" onSubmit={register}>
        <h2 className="span">Register an instrument</h2>
        <ErrorBox error={formError} />
        <Field label="Device ID" hint="Letters, digits, - _ . only">
          <input required pattern="[A-Za-z0-9_.\-]{3,64}" value={f.device_id} onChange={set("device_id")} />
        </Field>
        <Field label="Name"><input required value={f.name} onChange={set("name")} /></Field>
        <Field label="Model"><input value={f.model} onChange={set("model")} placeholder="e.g. Olympus Vanta C" /></Field>
        <Field label="Laboratory"><input value={f.laboratory} onChange={set("laboratory")} /></Field>
        <div className="form-actions"><button className="btn">Register</button></div>
      </form>
      <ErrorBox error={error} />
      <Loading loading={loading} />
      <Empty show={data?.length === 0}>No instruments yet.</Empty>
      {data?.length > 0 && (
        <div className="table-wrap"><table className="table">
          <thead><tr><th>Device</th><th>Model</th><th>Laboratory</th><th>Status</th><th>Last data</th><th></th></tr></thead>
          <tbody>
            {data.map((d) => (
              <tr key={d.id}>
                <td><b>{d.name}</b><br /><small className="muted">{d.device_id}</small></td>
                <td>{d.model || "-"}</td>
                <td>{d.laboratory || "-"}</td>
                <td><Badge>{d.active ? "Active" : "Suspended"}</Badge></td>
                <td>{d.last_seen_at ? fmtDateTime(d.last_seen_at) : "Never"}</td>
                <td className="actions">
                  <button className="btn sm ghost" onClick={() => toggle(d)}>{d.active ? "Deactivate" : "Activate"}</button>
                  <button className="btn sm ghost" onClick={() => rotate(d)}>New key</button>
                </td>
              </tr>
            ))}
          </tbody>
        </table></div>
      )}
    </section>
  );
}
