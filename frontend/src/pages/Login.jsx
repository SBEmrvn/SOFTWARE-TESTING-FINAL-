import { useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../auth";
import { ErrorBox, Field } from "../ui";

export default function Login() {
  const { login } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try { await login(email.trim(), password); } catch (err) { setError(err); } finally { setBusy(false); }
  };

  return (
    <div className="auth-wrap">
      <form className="card narrow" onSubmit={submit}>
        <h1>Log in</h1>
        <p className="muted">Mineral analysis, verification and trading.</p>
        <ErrorBox error={error} />
        <Field label="Email">
          <input type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} />
        </Field>
        <Field label="Password">
          <input type="password" autoComplete="current-password" required value={password}
                 onChange={(e) => setPassword(e.target.value)} />
        </Field>
        <button className="btn full" disabled={busy}>{busy ? "Logging in…" : "Log in"}</button>
        <p className="muted center">No account? <Link to="/signup">Request access</Link></p>
        <p className="muted center">Have a report number? <Link to="/verify">Verify it without logging in</Link></p>
      </form>
    </div>
  );
}
