import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api } from "../api";
import { Badge, ErrorBox, fmtDate } from "../ui";

// FR-6.4: public page, no login. The QR code on each report opens /verify/<number>.
export default function Verify() {
  const { number } = useParams();
  const nav = useNavigate();
  const [input, setInput] = useState(number || "");
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!number) { setResult(null); return; }
    setInput(number);
    api(`/verify/${encodeURIComponent(number)}`, { auth: false }).then(setResult).catch(setError);
  }, [number]);

  const submit = (e) => {
    e.preventDefault();
    const n = input.trim().toUpperCase();
    if (n) nav(`/verify/${encodeURIComponent(n)}`);
  };

  return (
    <div className="auth-wrap">
      <div className="card narrow">
        <h1>Verify a report</h1>
        <p className="muted">Enter the report number printed on an OreConnect analysis report, or scan its QR code.</p>
        <form className="row" onSubmit={submit}>
          <input aria-label="Report number" placeholder="OCR-2026-XXXXXXXX" value={input}
                 onChange={(e) => setInput(e.target.value)} />
          <button className="btn">Verify</button>
        </form>
        <ErrorBox error={error} />
        {result && (
          <div className={`verify-result ${result.status.replace(" ", "-").toLowerCase()}`}>
            <div className="verify-status"><Badge>{result.status}</Badge> <code>{result.report_number}</code></div>
            {result.status === "Valid" && (
              <dl className="kv">
                <dt>Sample</dt><dd>{result.sample_code}</dd>
                <dt>Mineral</dt><dd>{result.mineral}</dd>
                <dt>Sample type</dt><dd>{result.sample_type}</dd>
                <dt>Source</dt><dd>{result.source_location}</dd>
                <dt>Approved</dt><dd>{fmtDate(result.approved_on)}</dd>
                {result.laboratory && <><dt>Laboratory</dt><dd>{result.laboratory}</dd></>}
              </dl>
            )}
            {result.status === "Revoked" && <p>This report was revoked by the laboratory and must not be relied on.</p>}
            {result.status === "Not Found" && <p>No approved report has this number. Check it and try again.</p>}
          </div>
        )}
      </div>
    </div>
  );
}
