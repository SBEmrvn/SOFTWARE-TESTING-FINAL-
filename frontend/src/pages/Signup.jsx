import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { ROLES } from "../auth";
import { ErrorBox, Field, Notice } from "../ui";

const REQUESTABLE = [ROLES.TECH, ROLES.MANAGER, ROLES.COMPANY, ROLES.BUYER];

export default function Signup() {
  const [f, setF] = useState({ email: "", password: "", full_name: "", organization: "", phone: "", requested_role: ROLES.BUYER });
  const [error, setError] = useState(null);
  const [done, setDone] = useState(false);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    setError(null);
    try {
      await api("/auth/signup", { method: "POST", body: f, auth: false });
      setDone(true);
    } catch (err) { setError(err); }
  };

  if (done) {
    return (
      <div className="auth-wrap"><div className="card narrow">
        <Notice>Request sent. An Administrator must approve your account before you can log in.</Notice>
        <Link className="btn" to="/login">Back to login</Link>
      </div></div>
    );
  }
  return (
    <div className="auth-wrap">
      <form className="card narrow" onSubmit={submit}>
        <h1>Request an account</h1>
        <ErrorBox error={error} />
        <Field label="Full name"><input required minLength={2} value={f.full_name} onChange={set("full_name")} /></Field>
        <Field label="Email"><input type="email" required value={f.email} onChange={set("email")} /></Field>
        <Field label="Password" hint="At least 8 characters">
          <input type="password" required minLength={8} autoComplete="new-password" value={f.password} onChange={set("password")} />
        </Field>
        <Field label="I am a">
          <select value={f.requested_role} onChange={set("requested_role")}>
            {REQUESTABLE.map((r) => <option key={r}>{r}</option>)}
          </select>
        </Field>
        <Field label="Organisation" hint="Laboratory, company or buyer organisation">
          <input value={f.organization} onChange={set("organization")} />
        </Field>
        <Field label="Phone"><input value={f.phone} onChange={set("phone")} /></Field>
        <button className="btn full">Send request</button>
        <p className="muted center"><Link to="/login">Back to login</Link></p>
      </form>
    </div>
  );
}
