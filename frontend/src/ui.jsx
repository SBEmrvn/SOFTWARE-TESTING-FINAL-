import { useCallback, useEffect, useState } from "react";

export function useLoad(fn, deps = []) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(true);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const reload = useCallback(() => {
    setLoading(true);
    return fn().then((d) => { setData(d); setError(null); }).catch(setError).finally(() => setLoading(false));
  }, deps);
  useEffect(() => { reload(); }, [reload]);
  return { data, error, loading, reload, setData };
}

export function ErrorBox({ error }) {
  if (!error) return null;
  return (
    <div className="alert error" role="alert">
      <strong>{error.message || String(error)}</strong>
      {error.errors?.length > 0 && <ul>{error.errors.map((e, i) => <li key={i}>{e}</li>)}</ul>}
    </div>
  );
}

export function Notice({ children, kind = "success" }) {
  if (!children) return null;
  return <div className={`alert ${kind}`} role="status">{children}</div>;
}

export function Field({ label, hint, children }) {
  return (
    <label className="field">
      <span className="label">{label}</span>
      {children}
      {hint && <small className="hint">{hint}</small>}
    </label>
  );
}

const STATUS_CLASS = {
  Received: "grey", Analysed: "blue", "Under Review": "amber", Approved: "green", Rejected: "red",
  Submitted: "amber", Pending: "amber", Active: "green", Suspended: "red", Draft: "grey",
  Published: "green", Withdrawn: "grey", Valid: "green", Revoked: "red", "Not Found": "grey",
  Accepted: "green", Overridden: "blue",
};

export function Badge({ children }) {
  return <span className={`badge ${STATUS_CLASS[children] || "grey"}`}>{children}</span>;
}

export const fmtDate = (d) => (d ? new Date(d).toLocaleDateString() : "-");
export const fmtDateTime = (d) => (d ? new Date(d).toLocaleString() : "-");
export const money = (n) => `$${Number(n).toLocaleString(undefined, { maximumFractionDigits: 2 })}`;

export function Loading({ loading }) {
  return loading ? <p className="muted">Loading…</p> : null;
}

export function Empty({ show, children }) {
  return show ? <p className="muted empty">{children}</p> : null;
}
