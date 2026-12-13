"""FR-7 Mineral Marketplace."""
import pytest

from app.models import Role

fr = pytest.mark.fr


def listing_body(report_id=None, **over):
    b = {"mineral_type": "Cassiterite", "quantity_tonnes": 20, "grade_percent": 71.5, "location": "Rutsiro, Rwanda",
         "price_usd_per_tonne": 18500, "report_id": report_id}
    b.update(over)
    return b


@pytest.fixture
def company(actors):
    return actors[Role.COMPANY][1]


@pytest.fixture
def buyer(actors):
    return actors[Role.BUYER][1]


@pytest.fixture
def published(client, flow, company):
    def _make(**over):
        rep = flow.approved_report()
        lst = client.post("/api/listings", json=listing_body(rep["id"], **over), headers=company).json()
        r = client.post(f"/api/listings/{lst['id']}/publish", headers=company)
        assert r.status_code == 200, r.text
        return r.json()

    return _make


@fr("FR-7.1")
def test_company_creates_listing(client, company):
    r = client.post("/api/listings", json=listing_body(), headers=company)
    assert r.status_code == 201
    for k in ("mineral_type", "quantity_tonnes", "grade_percent", "location", "price_usd_per_tonne"):
        assert r.json()[k] == listing_body()[k]
    assert r.json()["status"] == "Draft"


@fr("FR-7.1")
@pytest.mark.parametrize("field,value", [("quantity_tonnes", 0), ("grade_percent", 101), ("price_usd_per_tonne", -5),
                                         ("mineral_type", ""), ("location", None)])
def test_listing_fields_validated(client, company, field, value):
    assert client.post("/api/listings", json=listing_body(**{field: value}), headers=company).status_code == 422


@fr("FR-7.2")
def test_cannot_publish_without_report(client, company):
    lst = client.post("/api/listings", json=listing_body(), headers=company).json()
    r = client.post(f"/api/listings/{lst['id']}/publish", headers=company)
    assert r.status_code == 422


@fr("FR-7.2")
def test_cannot_link_unapproved_report(client, flow, company):
    s = flow.register()
    flow.xrf(s["id"])
    flow.ai(s["id"])
    rep = flow.submit(s["id"])
    assert client.post("/api/listings", json=listing_body(rep["id"]), headers=company).status_code == 422


@fr("FR-7.2")
def test_cannot_link_another_companys_report(client, flow, make_user, login):
    rep = flow.approved_report()
    other = login(make_user(Role.COMPANY))
    assert client.post("/api/listings", json=listing_body(rep["id"]), headers=other).status_code == 422


@fr("FR-7.2")
def test_publish_with_approved_report(published):
    lst = published()
    assert lst["status"] == "Published" and lst["report_number"].startswith("OCR-")


@fr("FR-7.2")
def test_revoked_report_hides_listing_and_blocks_publish(client, actors, flow, company, buyer):
    rep = flow.approved_report()
    lst = client.post("/api/listings", json=listing_body(rep["id"]), headers=company).json()
    client.post(f"/api/listings/{lst['id']}/publish", headers=company)
    assert len(client.get("/api/listings", headers=buyer).json()) == 1
    client.post(f"/api/reports/{rep['id']}/revoke", json={"reason": "error"}, headers=actors[Role.MANAGER][1])
    assert client.get("/api/listings", headers=buyer).json() == []
    assert client.post(f"/api/listings/{lst['id']}/publish", headers=company).status_code == 422


@fr("FR-7.3")
def test_draft_listings_not_visible_to_buyers(client, company, buyer):
    client.post("/api/listings", json=listing_body(), headers=company)
    assert client.get("/api/listings", headers=buyer).json() == []


@fr("FR-7.3")
def test_search_and_filter(client, published, buyer):
    a = published(mineral_type="Cassiterite", grade_percent=72, quantity_tonnes=20, location="Rutsiro")
    b = published(mineral_type="Coltan", grade_percent=30, quantity_tonnes=5, location="Rubavu")
    c = published(mineral_type="Cassiterite", grade_percent=60, quantity_tonnes=100, location="Ngororero")

    def ids(**params):
        return {x["id"] for x in client.get("/api/listings", params=params, headers=buyer).json()}

    assert ids() == {a["id"], b["id"], c["id"]}
    assert ids(mineral_type="cassiterite") == {a["id"], c["id"]}
    assert ids(min_grade=65) == {a["id"]}
    assert ids(max_grade=35) == {b["id"]}
    assert ids(min_quantity=10, max_quantity=50) == {a["id"]}
    assert ids(location="rub") == {b["id"]}
    assert ids(mineral_type="Cassiterite", location="Ngororero") == {c["id"]}
    assert ids(mineral_type="Gold") == set()


@fr("FR-7.3")
def test_search_rejects_bad_parameters(client, buyer):
    assert client.get("/api/listings", params={"min_grade": 500}, headers=buyer).status_code == 422
    assert client.get("/api/listings", params={"sort": "drop table"}, headers=buyer).status_code == 422


@fr("FR-7.4")
def test_buyer_views_report_behind_listing(client, published, buyer):
    lst = published()
    r = client.get(f"/api/reports/{lst['report_id']}", headers=buyer)
    assert r.status_code == 200 and r.json()["report_number"] == lst["report_number"]
    assert client.get(f"/api/reports/{lst['report_id']}/pdf", headers=buyer).status_code == 200


@fr("FR-7.4")
def test_buyer_cannot_view_report_not_behind_published_listing(client, flow, buyer):
    rep = flow.approved_report()
    assert client.get(f"/api/reports/{rep['id']}", headers=buyer).status_code == 404


@fr("FR-7.5")
def test_buyer_sends_enquiry_and_seller_sees_it(client, published, buyer, company):
    lst = published()
    r = client.post(f"/api/listings/{lst['id']}/enquiries", json={"message": "Interested in 10 t, FOB Kigali?",
                                                                  "quantity_tonnes": 10}, headers=buyer)
    assert r.status_code == 201
    seen = client.get("/api/enquiries", headers=company).json()
    assert len(seen) == 1 and seen[0]["message"].startswith("Interested") and seen[0]["buyer_email"]


@fr("FR-7.5")
def test_enquiry_validation_and_draft_listing(client, company, buyer, published):
    lst = published()
    assert client.post(f"/api/listings/{lst['id']}/enquiries", json={"message": "hi"}, headers=buyer).status_code == 422
    draft = client.post("/api/listings", json=listing_body(), headers=company).json()
    r = client.post(f"/api/listings/{draft['id']}/enquiries", json={"message": "Is this available?"}, headers=buyer)
    assert r.status_code == 404


@fr("FR-7.5")
def test_seller_does_not_see_other_sellers_enquiries(client, published, buyer, make_user, login):
    lst = published()
    client.post(f"/api/listings/{lst['id']}/enquiries", json={"message": "Interested please"}, headers=buyer)
    other = login(make_user(Role.COMPANY))
    assert client.get("/api/enquiries", headers=other).json() == []
