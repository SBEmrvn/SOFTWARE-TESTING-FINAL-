import { useState } from "react";
import { Link } from "react-router-dom";
import { api, qs } from "../../api";
import { Empty, ErrorBox, Field, Loading, money, useLoad } from "../../ui";

const EMPTY = { mineral_type: "", min_grade: "", max_grade: "", min_quantity: "", max_quantity: "", location: "", sort: "newest" };

// FR-7.3
export default function Marketplace() {
  const [f, setF] = useState(EMPTY);
  const [query, setQuery] = useState(EMPTY);
  const { data, error, loading } = useLoad(() => api(`/listings${qs(query)}`), [JSON.stringify(query)]);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  return (
    <section>
      <h1>Verified mineral listings</h1>
      <p className="muted">Every listing is backed by a laboratory report approved by a Lab Manager.</p>
      <form className="card filters-form" onSubmit={(e) => { e.preventDefault(); setQuery(f); }}>
        <Field label="Mineral"><input value={f.mineral_type} onChange={set("mineral_type")} placeholder="e.g. Cassiterite" /></Field>
        <Field label="Location"><input value={f.location} onChange={set("location")} placeholder="District or country" /></Field>
        <Field label="Grade (%)">
          <div className="range"><input aria-label="Minimum grade" type="number" min="0" max="100" step="any" placeholder="min" value={f.min_grade} onChange={set("min_grade")} />
            <input aria-label="Maximum grade" type="number" min="0" max="100" step="any" placeholder="max" value={f.max_grade} onChange={set("max_grade")} /></div>
        </Field>
        <Field label="Quantity (t)">
          <div className="range"><input aria-label="Minimum quantity" type="number" min="0" step="any" placeholder="min" value={f.min_quantity} onChange={set("min_quantity")} />
            <input aria-label="Maximum quantity" type="number" min="0" step="any" placeholder="max" value={f.max_quantity} onChange={set("max_quantity")} /></div>
        </Field>
        <Field label="Sort by">
          <select value={f.sort} onChange={set("sort")}>
            <option value="newest">Newest</option><option value="price_asc">Price: low to high</option>
            <option value="price_desc">Price: high to low</option><option value="grade_desc">Highest grade</option>
          </select>
        </Field>
        <div className="form-actions">
          <button type="button" className="btn ghost" onClick={() => { setF(EMPTY); setQuery(EMPTY); }}>Clear</button>
          <button className="btn">Search</button>
        </div>
      </form>
      <ErrorBox error={error} />
      <Loading loading={loading} />
      <Empty show={data?.length === 0}>No listings match these filters.</Empty>
      <div className="cards">
        {data?.map((l) => (
          <Link key={l.id} to={`/market/${l.id}`} className="card listing link">
            <div className="pagehead"><h2>{l.mineral_type}</h2><span className="verified">✓ Verified</span></div>
            <p className="price">{money(l.price_usd_per_tonne)} <small>/ tonne</small></p>
            <dl className="kv">
              <dt>Grade</dt><dd>{l.grade_percent}%</dd>
              <dt>Quantity</dt><dd>{l.quantity_tonnes} t</dd>
              <dt>Location</dt><dd>{l.location}</dd>
              <dt>Seller</dt><dd>{l.company_name}</dd>
            </dl>
          </Link>
        ))}
      </div>
    </section>
  );
}
