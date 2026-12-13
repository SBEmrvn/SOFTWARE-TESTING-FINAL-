import { Link } from "react-router-dom";
import { api } from "../../api";
import { ROLES, useAuth } from "../../auth";
import { Empty, ErrorBox, fmtDateTime, Loading, useLoad } from "../../ui";

export default function Enquiries() {
  const { user } = useAuth();
  const isBuyer = user.role === ROLES.BUYER;
  const { data, error, loading } = useLoad(() => api("/enquiries"));
  return (
    <section>
      <h1>{isBuyer ? "My enquiries" : "Enquiries from buyers"}</h1>
      <ErrorBox error={error} />
      <Loading loading={loading} />
      <Empty show={data?.length === 0}>{isBuyer ? "You have not sent any enquiries." : "No enquiries yet."}</Empty>
      <div className="cards">
        {data?.map((e) => (
          <article key={e.id} className="card">
            <div className="pagehead">
              <h2>{isBuyer ? <Link to={`/market/${e.listing_id}`}>{e.listing_mineral}</Link> : e.listing_mineral}</h2>
              <small className="muted">{fmtDateTime(e.created_at)}</small>
            </div>
            {!isBuyer && (
              <p><b>{e.buyer_name}</b>{e.buyer_organization ? `, ${e.buyer_organization}` : ""} ·{" "}
                <a href={`mailto:${e.buyer_email}`}>{e.buyer_email}</a></p>
            )}
            {e.quantity_tonnes && <p className="muted">Quantity wanted: {e.quantity_tonnes} t</p>}
            <p className="message">{e.message}</p>
          </article>
        ))}
      </div>
    </section>
  );
}
