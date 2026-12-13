import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, openFile } from "../../api";
import { ErrorBox, Field, fmtDate, Loading, money, Notice, useLoad } from "../../ui";
import { ReportBody } from "../lab/ReportPage";

// FR-7.4 and FR-7.5
export default function ListingDetail() {
  const { id } = useParams();
  const listing = useLoad(() => api(`/listings/${id}`), [id]);
  const l = listing.data;
  const report = useLoad(() => (l?.report_id ? api(`/reports/${l.report_id}`) : Promise.resolve(null)), [l?.report_id]);
  const [msg, setMsg] = useState("");

  if (listing.error) return <ErrorBox error={listing.error} />;
  if (!l) return <Loading loading />;
  return (
    <section>
      <p><Link to="/market">← Marketplace</Link></p>
      <div className="pagehead">
        <h1>{l.mineral_type}</h1>
        <span className="verified">✓ Report {l.report_number}</span>
      </div>
      <div className="grid2">
        <div className="card">
          <p className="price">{money(l.price_usd_per_tonne)} <small>/ tonne</small></p>
          <dl className="kv">
            <dt>Grade</dt><dd>{l.grade_percent}%</dd>
            <dt>Quantity</dt><dd>{l.quantity_tonnes} t</dd>
            <dt>Location</dt><dd>{l.location}</dd>
            <dt>Seller</dt><dd>{l.company_name}</dd>
            <dt>Listed</dt><dd>{fmtDate(l.published_at)}</dd>
          </dl>
          {l.description && <p>{l.description}</p>}
        </div>
        <EnquiryForm listing={l} onSent={() => setMsg("Enquiry sent to the seller.")} msg={msg} />
      </div>
      <div className="pagehead">
        <h2>Verified analysis report</h2>
        <div className="row">
          <Link className="btn ghost sm" to={`/verify/${l.report_number}`}>Check on verification page</Link>
          <button className="btn sm" onClick={() => openFile(`/reports/${l.report_id}/pdf`)}>Open PDF</button>
        </div>
      </div>
      <ErrorBox error={report.error} />
      {report.data && <ReportBody r={report.data} />}
    </section>
  );
}

function EnquiryForm({ listing, onSent, msg }) {
  const [message, setMessage] = useState("");
  const [qty, setQty] = useState("");
  const [error, setError] = useState(null);
  const send = async (e) => {
    e.preventDefault();
    setError(null);
    try {
      await api(`/listings/${listing.id}/enquiries`, { method: "POST", body: { message, quantity_tonnes: qty ? Number(qty) : null } });
      setMessage(""); setQty(""); onSent();
    } catch (err) { setError(err); }
  };
  return (
    <form className="card" onSubmit={send}>
      <h2>Contact the seller</h2>
      <Notice>{msg}</Notice>
      <ErrorBox error={error} />
      <Field label="Message" hint="Your name and email are shared with the seller">
        <textarea rows={4} required minLength={5} value={message} onChange={(e) => setMessage(e.target.value)} />
      </Field>
      <Field label="Quantity wanted (t, optional)"><input type="number" min="0.001" step="any" value={qty} onChange={(e) => setQty(e.target.value)} /></Field>
      <button className="btn">Send enquiry</button>
    </form>
  );
}
