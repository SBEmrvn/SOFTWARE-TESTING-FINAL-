"""Automated overall-system tests (testing plan section 9).

ST-02..ST-05 end-to-end workflows over HTTP, ST-06..ST-08 security, ST-10 and ST-12 performance,
ST-15 data integrity and reliability. ST-01, ST-09, ST-11, ST-13, ST-14 and the restart part of ST-15 are run
manually or with separate tools and recorded in results/manual.json.
"""
import io
import random
import statistics
import string
import time
from datetime import date

import httpx
import pytest
from pypdf import PdfReader
from sqlalchemy import text

from app.models import Role, User
from conftest import CASSITERITE, PASSWORD, engine, peek, sample_payload


def listing_body(report_id, **over):
    b = {"mineral_type": "Cassiterite", "quantity_tonnes": 20, "grade_percent": 71.5, "location": "Rutsiro",
         "price_usd_per_tonne": 18500, "report_id": report_id}
    b.update(over)
    return b


# ------------------------------------------------------------------ workflows
def test_ST_02_rejection_loop(client, actors, flow, record_property):
    mgr = actors[Role.MANAGER][1]
    s, rep = flow.submitted()
    rej = client.post(f"/api/reports/{rep['id']}/review", json={"approve": False, "comment": "Fe value looks wrong"}, headers=mgr).json()
    flow.xrf(s["id"], [{"element": "Sn", "concentration": 72.0, "unit": "%"}, {"element": "Fe", "concentration": 1.9, "unit": "%"},
                       {"element": "Si", "concentration": 3.8, "unit": "%"}])
    flow.ai(s["id"])
    rep2 = flow.submit(s["id"])
    ok = flow.approve(rep2["id"])
    first = client.get(f"/api/reports/{rep['id']}", headers=mgr).json()
    record_property("actual", f"first report {rej['status']} ('{rej['review_comment']}', number {first['report_number']}); resubmitted report {ok['status']} number {ok['report_number']}")
    assert rej["status"] == "Rejected" and first["report_number"] is None and ok["status"] == "Approved" and ok["report_number"]


def test_ST_03_device_path(client, actors, flow, record_property):
    admin, tech = actors[Role.ADMIN][1], actors[Role.TECHNICIAN][1]
    dev = client.post("/api/devices", json={"device_id": "XRF-ST-03", "name": "Lab XRF"}, headers=admin).json()
    s = flow.register()
    ing = client.post("/api/iot/ingest", json={"sample_code": s["sample_code"], "measurements": CASSITERITE},
                      headers={"X-Device-Id": dev["device_id"], "X-Device-Key": dev["device_key"]})
    flow.ai(s["id"])
    rep = flow.approve(flow.submit(s["id"])["id"])
    dash = client.get("/api/dashboard", headers=admin).json()["devices"][0]
    record_property("actual", f"device ingest {ing.status_code} source={ing.json()['source']}; report {rep['status']} {rep['report_number']}; dashboard device active={dash['active']} last data={dash['last_seen_at']}")
    assert ing.json()["source"] == "Device" and rep["status"] == "Approved" and dash["active"] and dash["last_seen_at"]


def test_ST_04_revocation(client, actors, flow, record_property):
    comp, buyer, mgr = actors[Role.COMPANY][1], actors[Role.BUYER][1], actors[Role.MANAGER][1]
    rep = flow.approved_report()
    l = client.post("/api/listings", json=listing_body(rep["id"]), headers=comp).json()
    client.post(f"/api/listings/{l['id']}/publish", headers=comp)
    client.post(f"/api/reports/{rep['id']}/revoke", json={"reason": "Contaminated container"}, headers=mgr)
    v = client.get(f"/api/verify/{rep['report_number']}").json()["status"]
    visible = len(client.get("/api/listings", headers=buyer).json())
    record_property("actual", f"verify page {v}; listings visible to buyer {visible}")
    assert v == "Revoked" and visible == 0


def test_ST_05_account_lifecycle(client, actors, record_property):
    ah = actors[Role.ADMIN][1]
    client.post("/api/auth/signup", json={"email": "life@example.com", "password": "Passw0rd!!", "full_name": "Life Cycle", "requested_role": "Buyer"})
    creds = {"email": "life@example.com", "password": "Passw0rd!!"}
    pending = client.post("/api/auth/login", json=creds).status_code
    uid = [u for u in client.get("/api/users", headers=ah).json() if u["email"] == "life@example.com"][0]["id"]
    client.patch(f"/api/users/{uid}", json={"status": "Active"}, headers=ah)
    r = client.post("/api/auth/login", json=creds)
    use = client.get("/api/listings", headers={"Authorization": f"Bearer {r.json()['access_token']}"}).status_code
    client.patch(f"/api/users/{uid}", json={"status": "Suspended"}, headers=ah)
    blocked = client.get("/api/listings", headers={"Authorization": f"Bearer {r.json()['access_token']}"}).status_code
    record_property("actual", f"pending login {pending}; active login {r.status_code}, uses marketplace {use}; after suspension {blocked}")
    assert pending == 403 and r.status_code == 200 and use == 200 and blocked == 401


# ------------------------------------------------------------------ security
A, T, M, C, B = Role.ADMIN, Role.TECHNICIAN, Role.MANAGER, Role.COMPANY, Role.BUYER
# Expected access per endpoint, from SRS section 2.3 (who may use each function). None = public.
ACCESS = [
    ("GET", "/api/auth/me", {A, T, M, C, B}), ("GET", "/api/users", {A}), ("POST", "/api/users", {A}),
    ("PATCH", "/api/users/1", {A}), ("GET", "/api/companies", {A, T, M}), ("GET", "/api/dashboard", {A}),
    ("POST", "/api/devices", {A}), ("GET", "/api/devices", {A}), ("PATCH", "/api/devices/1", {A}), ("POST", "/api/devices/1/rotate-key", {A}),
    ("POST", "/api/samples", {T}), ("GET", "/api/samples", {T, M}), ("GET", "/api/samples/1", {T, M}),
    ("POST", "/api/samples/1/xrf", {T}), ("GET", "/api/samples/1/xrf", {T, M}), ("GET", "/api/xrf/template.csv", {T}),
    ("POST", "/api/samples/1/ai-analysis", {T}), ("GET", "/api/samples/1/ai-analysis", {T, M}),
    ("POST", "/api/samples/1/reports", {T}), ("GET", "/api/reports", {T, M, C}), ("GET", "/api/reports/1", {T, M, C, B}),
    ("POST", "/api/reports/1/review", {M}), ("POST", "/api/reports/1/revoke", {M}),
    ("POST", "/api/listings", {C}), ("PUT", "/api/listings/1", {C}), ("POST", "/api/listings/1/publish", {C}),
    ("POST", "/api/listings/1/withdraw", {C}), ("GET", "/api/listings/mine", {C}), ("GET", "/api/listings", {B}),
    ("GET", "/api/listings/1", {B, C}), ("POST", "/api/listings/1/enquiries", {B}), ("GET", "/api/enquiries", {C, B}),
    ("GET", "/api/verify/OCR-2026-AAAAAAAA", None), ("GET", "/api/minerals", None), ("GET", "/api/health", None),
]


def test_ST_06_access_control_sweep(client, actors, record_property):
    problems, calls = [], 0
    for method, path, allowed in ACCESS:
        for role in [*Role, None]:
            headers = actors[role][1] if role else {}
            r = client.request(method, path, headers=headers, json={} if method in ("POST", "PUT", "PATCH") else None)
            calls += 1
            denied = r.status_code in (401, 403)
            should_allow = allowed is None or (role in allowed)
            if should_allow and denied:
                problems.append(f"{role} blocked on {method} {path} ({r.status_code})")
            if not should_allow and not denied:
                problems.append(f"{role} NOT blocked on {method} {path} ({r.status_code})")
            if role is None and allowed is not None and r.status_code != 401:
                problems.append(f"no token on {method} {path} gave {r.status_code}, expected 401")
    record_property("actual", f"{calls} calls over {len(ACCESS)} endpoints x 6 identities; mismatches: {problems or 'none'}")
    assert problems == []


def test_ST_07_input_and_data_protection(client, actors, db, record_property):
    tech = actors[Role.TECHNICIAN][1]
    xss = "<script>alert(1)</script>"
    r = client.post("/api/samples", json=sample_payload(client_name=xss, notes="' OR 1=1 --"), headers=tech)
    stored_as_text = r.json()["client_name"] == xss
    search = client.get("/api/samples", params={"search": "' OR 1=1 --"}, headers=tech)
    hashes = [u.password_hash for u in db.query(User)]
    dev = client.post("/api/devices", json={"device_id": "XRF-SEC", "name": "Security test XRF"}, headers=actors[Role.ADMIN][1]).json()
    dev_hash = peek(lambda s: s.execute(text("SELECT secret_hash FROM devices WHERE device_id='XRF-SEC'")).scalar())
    headers = client.get("/api/health").headers
    record_property("actual", f"script text stored as plain text={stored_as_text} (JSON, not executed by API); SQL text search -> HTTP {search.status_code}, {len(search.json())} rows; "
                              f"{sum(h.startswith('$2') for h in hashes)}/{len(hashes)} passwords bcrypt; device key hashed={dev_hash.startswith('$2') and dev_hash != dev['device_key']}; "
                              f"X-Content-Type-Options={headers.get('x-content-type-options')}, X-Frame-Options={headers.get('x-frame-options')}")
    assert stored_as_text and search.status_code == 200 and len(search.json()) == 0
    assert all(h.startswith("$2") for h in hashes) and dev_hash.startswith("$2")
    assert headers.get("x-content-type-options") == "nosniff" and headers.get("x-frame-options") == "DENY"


def test_ST_08_public_verification_privacy(client, flow, record_property):
    rep = flow.approved_report()
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    random.seed(8)
    tries = ["OCR-2026-" + "".join(random.choice(alphabet) for _ in range(8)) for _ in range(50)]
    found = [n for n in tries if client.get(f"/api/verify/{n}").json()["status"] != "Not Found"]
    valid = client.get(f"/api/verify/{rep['report_number']}").json()
    shown = sorted(k for k, v in valid.items() if v is not None)
    record_property("actual", f"50 random numbers -> {len(found)} found; Valid response shows {shown}")
    assert found == [] and set(shown) <= {"report_number", "status", "sample_code", "mineral", "sample_type", "source_location", "approved_on", "laboratory"}


# ------------------------------------------------------------------ performance
def _seed_volume(company_id, tech_id, report_id):
    with engine.begin() as conn:
        conn.execute(text("""
            INSERT INTO samples (sample_code, client_name, source_location, date_received, weight_kg, sample_type, status, registered_by_id, created_at)
            SELECT 'OC-2026-' || lpad((100000 + g)::text, 6, '0'), 'Volume Client ' || g, 'District ' || (g % 30), DATE '2026-10-01',
                   1 + (g % 50), 'Raw ore', 'Received', :tech, now()
            FROM generate_series(1, 5000) AS g"""), {"tech": tech_id})
        conn.execute(text("""
            INSERT INTO listings (company_id, report_id, mineral_type, quantity_tonnes, grade_percent, location, price_usd_per_tonne, status, created_at, published_at)
            SELECT :company, :report, (ARRAY['Cassiterite','Coltan','Wolframite','Beryl'])[1 + g % 4], 1 + (g % 200), 20 + (g % 70),
                   'District ' || (g % 30), 5000 + g, 'Published', now(), now()
            FROM generate_series(1, 1000) AS g"""), {"company": company_id, "report": report_id})


def _p95(samples):
    return statistics.quantiles(samples, n=20)[18]


def test_ST_10_response_times(live_server, actors, flow, record_property):
    rep = flow.approved_report()
    company, tech, buyer = actors[Role.COMPANY][0], actors[Role.TECHNICIAN][0], actors[Role.BUYER][0]
    _seed_volume(company.id, tech.id, rep["id"])
    with httpx.Client(base_url=live_server, timeout=30) as http:
        def token(u):
            return {"Authorization": "Bearer " + http.post("/api/auth/login", json={"email": u.email, "password": PASSWORD}).json()["access_token"]}
        th, bh = token(tech), token(buyer)
        timings = {"login": [], "sample list": [], "listing search": []}
        for _ in range(50):
            t0 = time.perf_counter(); http.post("/api/auth/login", json={"email": buyer.email, "password": PASSWORD}); timings["login"].append(time.perf_counter() - t0)
            t0 = time.perf_counter(); r1 = http.get("/api/samples", headers=th); timings["sample list"].append(time.perf_counter() - t0)
            t0 = time.perf_counter(); r2 = http.get("/api/listings", params={"mineral_type": "Cassiterite", "min_grade": 50}, headers=bh); timings["listing search"].append(time.perf_counter() - t0)
    p95 = {k: round(_p95(v), 3) for k, v in timings.items()}
    record_property("actual", f"5,000 samples / 1,000 listings, 50 iterations each, 1 user, same laptop: p95 seconds {p95}; median {{{', '.join(f'{k}: {statistics.median(v):.3f}' for k, v in timings.items())}}}; sample list returned {len(r1.json())} rows, search {len(r2.json())}")
    assert all(v <= 1.0 for v in p95.values())


def test_ST_12_large_import(client, actors, flow, record_property):
    s = flow.register()
    elements = ["Sn", "Fe", "Si", "Ta", "Nb", "W", "Mn", "Al", "Ti", "Ca", "Mg", "K", "Cu", "Pb", "Zn", "As", "S", "P", "Li", "Be"]
    rows = "element,concentration,unit\n" + "".join(f"{elements[i % len(elements)]},{(i % 7) + 0.5},%\n" for i in range(200))
    t0 = time.perf_counter()
    r = client.post(f"/api/samples/{s['id']}/xrf/import", headers=actors[Role.TECHNICIAN][1], files={"file": ("big.csv", rows.encode(), "text/csv")})
    secs = time.perf_counter() - t0
    errors = r.json()["detail"]["errors"] if r.status_code == 422 else []
    record_property("actual", f"200-row file answered in {secs:.2f} s with HTTP {r.status_code}; {len(errors)} row messages (duplicate elements) e.g. '{errors[0] if errors else ''}'")
    assert secs <= 3.0 and r.status_code in (201, 422)


# ------------------------------------------------------------------ data integrity and reliability
def _api_workflow(client, flow, actors):
    comp, buyer = actors[Role.COMPANY][1], actors[Role.BUYER][1]
    rep = flow.approved_report()
    l = client.post("/api/listings", json=listing_body(rep["id"]), headers=comp).json()
    client.post(f"/api/listings/{l['id']}/publish", headers=comp)
    found = [x for x in client.get("/api/listings", headers=buyer).json() if x["id"] == l["id"]]
    ok = client.post(f"/api/listings/{l['id']}/enquiries", json={"message": "Interested, please call"}, headers=buyer).status_code == 201
    v = client.get(f"/api/verify/{rep['report_number']}").json()["status"] == "Valid"
    return rep, bool(found) and ok and v


def test_ST_15_integrity_and_reliability(client, actors, flow, record_property):
    mgr = actors[Role.MANAGER][1]
    rep, _ = _api_workflow(client, flow, actors)
    db_row = peek(lambda s: s.execute(text("""SELECT s.sample_code, s.weight_kg, r.report_number, r.final_mineral FROM analysis_reports r
                                               JOIN samples s ON s.id = r.sample_id WHERE r.id = :id"""), {"id": rep["id"]}).one())
    pdf = " ".join(p.extract_text() for p in PdfReader(io.BytesIO(client.get(f"/api/reports/{rep['id']}/pdf", headers=mgr).content)).pages)
    same = (rep["sample"]["sample_code"] == db_row[0] and db_row[0] in pdf and rep["report_number"] == db_row[2] and db_row[2] in pdf
            and rep["final_mineral"] == db_row[3] and db_row[3] in pdf)
    runs = [_api_workflow(client, flow, actors)[1] for _ in range(20)]
    record_property("actual", f"sample code, report number and mineral identical in API, database and PDF={same}; workflow script passed {sum(runs)}/20 consecutive runs")
    assert same and all(runs)
