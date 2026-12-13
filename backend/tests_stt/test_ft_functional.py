"""Functional / black-box tests FT-01 .. FT-36 (testing plan section 7), run through the HTTP API.

Techniques: EP = equivalence partitioning, BVA = boundary values, DT = decision table, STT = state transition,
EG = error guessing. Tests whose ID ends in a letter (e.g. FT-16b) were added during execution by error guessing.
"""
import io
import json

import cv2
import numpy as np
import pytest
from openpyxl import Workbook
from pypdf import PdfReader

from app.iot.gateway import handle_mqtt_message
from app.models import Device, Role, Sample, User
from conftest import CASSITERITE, PASSWORD, sample_payload


def pdf_text(content: bytes) -> str:
    return " ".join(page.extract_text() for page in PdfReader(io.BytesIO(content)).pages)


# ============================================================ FR-1 users and access
def test_FT_01_login_valid(client, make_user, record_property):
    u = make_user(Role.BUYER)
    r = client.post("/api/auth/login", json={"email": u.email, "password": PASSWORD})
    record_property("actual", f"HTTP {r.status_code}; token issued={bool(r.json().get('access_token'))}; role={r.json()['user']['role']}")
    assert r.status_code == 200 and r.json()["access_token"] and r.json()["user"]["role"] == "Buyer"


def test_FT_02_login_wrong_password_and_unknown_email(client, make_user, record_property):
    u = make_user(Role.BUYER)
    a = client.post("/api/auth/login", json={"email": u.email, "password": "Wrong-pass-1"})
    b = client.post("/api/auth/login", json={"email": "nobody@example.com", "password": PASSWORD})
    record_property("actual", f"wrong password: {a.status_code} '{a.json()['detail']}'; unknown email: {b.status_code} '{b.json()['detail']}'")
    assert a.status_code == b.status_code == 401 and a.json()["detail"] == b.json()["detail"] == "Incorrect email or password"


def test_FT_03_login_malformed_or_missing(client, record_property):
    a = client.post("/api/auth/login", json={"email": "not-an-email", "password": "x"})
    b = client.post("/api/auth/login", json={"email": "a@example.com", "password": ""})
    record_property("actual", f"malformed email: {a.status_code}; empty password: {b.status_code}")
    assert a.status_code == 422 and b.status_code == 422


def test_FT_04_signup_one_role_admin_refused(client, record_property):
    a = client.post("/api/auth/signup", json={"email": "new@example.com", "password": "Passw0rd!!", "full_name": "New Buyer", "requested_role": "Buyer"})
    b = client.post("/api/auth/signup", json={"email": "adm@example.com", "password": "Passw0rd!!", "full_name": "Wants Admin", "requested_role": "Administrator"})
    record_property("actual", f"Buyer: {a.status_code} status={a.json().get('status')} role={a.json().get('role')}; Administrator: {b.status_code}")
    assert a.status_code == 201 and a.json()["status"] == "Pending" and a.json()["role"] == "Buyer" and b.status_code == 422


def test_FT_05_admin_creates_user(client, actors, record_property):
    h = actors[Role.ADMIN][1]
    a = client.post("/api/users", headers=h, json={"email": "t2@example.com", "password": "Passw0rd!!", "full_name": "Tech Two", "role": "Lab Technician"})
    b = client.post("/api/users", headers=h, json={"email": "t3@example.com", "password": "Passw0rd!!", "full_name": "Tech Three", "role": "Superuser"})
    record_property("actual", f"Lab Technician: {a.status_code} {a.json().get('status')}; 'Superuser': {b.status_code}")
    assert a.status_code == 201 and a.json()["role"] == "Lab Technician" and a.json()["status"] == "Active" and b.status_code == 422


DENIED = [
    (Role.BUYER, "POST", "/api/samples"), (Role.COMPANY, "GET", "/api/samples"), (Role.MANAGER, "POST", "/api/samples"),
    (Role.TECHNICIAN, "GET", "/api/users"), (Role.TECHNICIAN, "POST", "/api/devices"), (Role.BUYER, "GET", "/api/dashboard"),
    (Role.TECHNICIAN, "POST", "/api/reports/1/review"), (Role.BUYER, "POST", "/api/listings"), (Role.COMPANY, "GET", "/api/listings"),
    (Role.ADMIN, "GET", "/api/listings"),
]


def test_FT_06_role_matrix_denied(client, actors, record_property):
    codes = []
    for role, method, path in DENIED:
        r = client.request(method, path, headers=actors[role][1], json={} if method == "POST" else None)
        codes.append(f"{role.value} {method} {path} -> {r.status_code}")
    record_property("actual", "; ".join(codes))
    assert all(c.endswith("403") for c in codes)


def test_FT_07_no_token_or_forged(client, record_property):
    a = client.get("/api/samples")
    b = client.get("/api/samples", headers={"Authorization": "Bearer eyJhbGciOiJIUzI1NiJ9.e30.forged"})
    record_property("actual", f"no token: {a.status_code}; forged: {b.status_code}")
    assert a.status_code == b.status_code == 401


def test_FT_08_pending_then_approved(client, actors, make_user, record_property):
    from app.models import AccountStatus
    u = make_user(Role.BUYER, status=AccountStatus.PENDING)
    a = client.post("/api/auth/login", json={"email": u.email, "password": PASSWORD})
    client.patch(f"/api/users/{u.id}", json={"status": "Active"}, headers=actors[Role.ADMIN][1])
    b = client.post("/api/auth/login", json={"email": u.email, "password": PASSWORD})
    record_property("actual", f"pending login: {a.status_code} '{a.json()['detail']}'; after approval: {b.status_code}")
    assert a.status_code == 403 and "waiting for" in a.json()["detail"] and b.status_code == 200


def test_FT_09_suspend_and_self_suspend(client, actors, record_property):
    buyer, bh = actors[Role.BUYER]
    admin, ah = actors[Role.ADMIN]
    client.patch(f"/api/users/{buyer.id}", json={"status": "Suspended"}, headers=ah)
    a = client.get("/api/auth/me", headers=bh)
    b = client.post("/api/auth/login", json={"email": buyer.email, "password": PASSWORD})
    c = client.patch(f"/api/users/{admin.id}", json={"status": "Suspended"}, headers=ah)
    record_property("actual", f"next request: {a.status_code}; login: {b.status_code}; self-suspend: {c.status_code}")
    assert a.status_code == 401 and b.status_code == 403 and c.status_code == 400


def test_FT_10_role_change_applies(client, actors, record_property):
    tech, th = actors[Role.TECHNICIAN]
    r = client.patch(f"/api/users/{tech.id}", json={"role": "Lab Manager"}, headers=actors[Role.ADMIN][1])
    after = client.post("/api/samples", json=sample_payload(), headers=th)
    record_property("actual", f"new role {r.json()['role']}; technician-only POST /api/samples now {after.status_code}")
    assert r.json()["role"] == "Lab Manager" and after.status_code == 403


def test_FT_11_dashboard_counts(client, actors, flow, record_property):
    flow.approved_report()
    flow.register()
    client.post("/api/devices", json={"device_id": "XRF-01", "name": "Niton"}, headers=actors[Role.ADMIN][1])
    d = client.get("/api/dashboard", headers=actors[Role.ADMIN][1]).json()
    record_property("actual", f"by status {d['samples_by_status']}; approved reports {d['approved_reports']}; active listings {d['active_listings']}; devices {[x['device_id'] for x in d['devices']]}")
    assert d["samples_by_status"]["Approved"] == 1 and d["samples_by_status"]["Received"] == 1
    assert d["approved_reports"] == 1 and d["active_listings"] == 0 and d["devices"][0]["active"] is True


def test_FT_11b_dashboard_active_listings_match_marketplace(client, actors, flow, record_property):
    """EG (added during execution): after a report is revoked its listing disappears from the marketplace,
    so the dashboard's 'active listings' should not count it either."""
    comp, buyer, mgr = actors[Role.COMPANY][1], actors[Role.BUYER][1], actors[Role.MANAGER][1]
    rep = flow.approved_report()
    lst = client.post("/api/listings", json={"mineral_type": "Cassiterite", "quantity_tonnes": 20, "grade_percent": 71,
                                             "location": "Rutsiro", "price_usd_per_tonne": 18000, "report_id": rep["id"]}, headers=comp).json()
    client.post(f"/api/listings/{lst['id']}/publish", headers=comp)
    client.post(f"/api/reports/{rep['id']}/revoke", json={"reason": "Sample mix-up"}, headers=mgr)
    visible = len(client.get("/api/listings", headers=buyer).json())
    counted = client.get("/api/dashboard", headers=actors[Role.ADMIN][1]).json()["active_listings"]
    record_property("actual", f"listings visible to buyers: {visible}; dashboard active listings: {counted}")
    assert counted == visible


# ============================================================ FR-2 samples
def test_FT_12_register_sample(client, actors, db, record_property):
    r = client.post("/api/samples", json=sample_payload(), headers=actors[Role.TECHNICIAN][1])
    body = r.json()
    record_property("actual", f"HTTP {r.status_code}; stored client={body['client_name']}, location={body['source_location']}, date={body['date_received']}, weight={body['weight_kg']}, type={body['sample_type']}, status={body['status']}")
    assert r.status_code == 201 and body["status"] == "Received"
    for k, v in sample_payload().items():
        assert body[k] == v


@pytest.mark.parametrize("field,value", [("client_name", ""), ("weight_kg", 0), ("weight_kg", -3), ("weight_kg", "heavy"),
                                         ("date_received", "2999-01-01"), ("weight_kg", 100000.1)],
                         ids=["empty-client", "weight-0", "weight-neg", "weight-text", "future-date", "weight-over-max"])
def test_FT_13_invalid_sample_fields(client, actors, db, record_property, field, value):
    p = sample_payload(); p[field] = value
    r = client.post("/api/samples", json=p, headers=actors[Role.TECHNICIAN][1])
    saved = db.query(Sample).count()
    record_property("actual", f"{field}={value!r}: HTTP {r.status_code}; rows saved {saved}")
    assert r.status_code == 422 and saved == 0


@pytest.mark.parametrize("weight", [0.001, 100000], ids=["min-0.001", "max-100000"])
def test_FT_13b_weight_boundaries_accepted(client, actors, record_property, weight):
    r = client.post("/api/samples", json=sample_payload(weight_kg=weight), headers=actors[Role.TECHNICIAN][1])
    record_property("actual", f"weight {weight}: HTTP {r.status_code}")
    assert r.status_code == 201


def test_FT_14_unique_sample_ids(client, actors, record_property):
    codes = [client.post("/api/samples", json=sample_payload(), headers=actors[Role.TECHNICIAN][1]).json()["sample_code"] for _ in range(15)]
    forced = client.post("/api/samples", json=sample_payload(sample_code="HACK-1"), headers=actors[Role.TECHNICIAN][1]).json()["sample_code"]
    record_property("actual", f"{len(set(codes))} distinct of 15, first {codes[0]}, last {codes[-1]}; client-sent code stored as {forced}")
    assert len(set(codes)) == 15 and all(c.startswith("OC-2026-") and len(c) == 14 for c in codes) and forced != "HACK-1"


def test_FT_15_status_transitions(client, actors, flow, record_property):
    tech, mgr = actors[Role.TECHNICIAN][1], actors[Role.MANAGER][1]
    st = lambda sid: client.get(f"/api/samples/{sid}", headers=mgr).json()["status"]
    s = flow.register(); path = [st(s["id"])]
    no_results = client.post(f"/api/samples/{s['id']}/reports", json={}, headers=tech).status_code
    flow.xrf(s["id"]); path.append(st(s["id"]))
    flow.ai(s["id"]); rep = flow.submit(s["id"]); path.append(st(s["id"]))
    add_while_review = client.post(f"/api/samples/{s['id']}/xrf", json={"measurements": CASSITERITE}, headers=tech).status_code
    flow.approve(rep["id"]); path.append(st(s["id"]))
    s2, rep2 = flow.submitted()
    client.post(f"/api/reports/{rep2['id']}/review", json={"approve": False, "comment": "redo"}, headers=mgr)
    record_property("actual", f"path {' -> '.join(path)}; second sample -> {st(s2['id'])}; submit without results {no_results}; add results while Under Review {add_while_review}")
    assert path == ["Received", "Analysed", "Under Review", "Approved"] and st(s2["id"]) == "Rejected"
    assert no_results == 409 and add_while_review == 422


# ============================================================ FR-3 XRF
def test_FT_16_manual_entry_normalised(client, flow, record_property):
    s = flow.register()
    rs = flow.xrf(s["id"], [{"element": "sn", "concentration": "71.5", "unit": "WT%"}])
    record_property("actual", f"stored {rs['measurements']}")
    assert rs["measurements"] == [{"element": "Sn", "concentration": 71.5, "unit": "%"}]


def test_FT_16b_ppm_above_one_million_rejected(client, actors, flow, record_property):
    """EG (added during execution): 1,000,000 ppm = 100 %. Percentages above 100 are rejected (FR-3.4),
    so a ppm value above 1,000,000 is equally impossible and should be rejected."""
    s = flow.register()
    r = client.post(f"/api/samples/{s['id']}/xrf", json={"measurements": [{"element": "Ta", "concentration": 2500000, "unit": "ppm"}]},
                    headers=actors[Role.TECHNICIAN][1])
    record_property("actual", f"2,500,000 ppm: HTTP {r.status_code} {r.json().get('detail', '') if r.status_code != 201 else 'saved'}")
    assert r.status_code == 422


def _xlsx(rows):
    wb = Workbook(); ws = wb.active
    for row in rows:
        ws.append(row)
    buf = io.BytesIO(); wb.save(buf)
    return buf.getvalue()


def test_FT_17_import_csv_and_excel(client, actors, flow, record_property):
    tech = actors[Role.TECHNICIAN][1]
    s1, s2 = flow.register(), flow.register()
    a = client.post(f"/api/samples/{s1['id']}/xrf/import", headers=tech,
                    files={"file": ("results.csv", b"Element,Concentration,Unit\nSn,70.2,%\nFe,1.1,%\n", "text/csv")})
    b = client.post(f"/api/samples/{s2['id']}/xrf/import", headers=tech,
                    files={"file": ("results.xlsx", _xlsx([["element", "concentration", "unit"], ["W", 55, "%"], ["Mn", 8, "%"]]), "application/octet-stream")})
    record_property("actual", f"CSV: {a.status_code} source={a.json().get('source')} file={a.json().get('file_name')}; XLSX: {b.status_code} source={b.json().get('source')}")
    assert a.status_code == b.status_code == 201 and a.json()["source"] == b.json()["source"] == "File import"


@pytest.mark.parametrize("name,content", [("d.txt", b"element,concentration,unit\nSn,1,%"), ("d.csv", b""),
                                          ("d.csv", b"el,conc\nSn,1"), ("d.xlsx", b"not excel")],
                         ids=["txt", "empty", "wrong-header", "corrupt-xlsx"])
def test_FT_18_import_bad_files(client, actors, flow, db, record_property, name, content):
    s = flow.register()
    r = client.post(f"/api/samples/{s['id']}/xrf/import", headers=actors[Role.TECHNICIAN][1], files={"file": (name, content, "application/octet-stream")})
    record_property("actual", f"{name}: HTTP {r.status_code} {r.json()['detail']}")
    assert r.status_code == 422


def test_FT_19_result_linked_to_one_sample(client, actors, flow, record_property):
    mgr = actors[Role.MANAGER][1]
    a, b = flow.register(), flow.register()
    rs = flow.xrf(a["id"])
    other = client.get(f"/api/samples/{b['id']}/xrf", headers=mgr).json()
    missing = client.post("/api/samples/9999/xrf", json={"measurements": CASSITERITE}, headers=actors[Role.TECHNICIAN][1]).status_code
    record_property("actual", f"set linked to sample {rs['sample_id']} (A={a['id']}); sample B sets {len(other)}; sample 9999 -> {missing}")
    assert rs["sample_id"] == a["id"] and other == [] and missing == 404


def test_FT_20_mixed_rows_nothing_saved(client, actors, flow, record_property):
    s = flow.register()
    rows = [{"element": "Sn", "concentration": 70, "unit": "%"}, {"element": "Zz", "concentration": -2, "unit": "%"}]
    r = client.post(f"/api/samples/{s['id']}/xrf", json={"measurements": rows}, headers=actors[Role.TECHNICIAN][1])
    saved = client.get(f"/api/samples/{s['id']}/xrf", headers=actors[Role.MANAGER][1]).json()
    status = client.get(f"/api/samples/{s['id']}", headers=actors[Role.MANAGER][1]).json()["status"]
    record_property("actual", f"HTTP {r.status_code}; errors {r.json()['detail']['errors']}; sets saved {len(saved)}; status {status}")
    assert r.status_code == 422 and len(r.json()["detail"]["errors"]) == 2 and saved == [] and status == "Received"


# ============================================================ FR-4 AI
def test_FT_21_ai_suggestion(client, actors, flow, record_property):
    s = flow.register(); flow.xrf(s["id"])
    ai = flow.ai(s["id"])
    s2 = flow.register()
    none = client.post(f"/api/samples/{s2['id']}/ai-analysis", headers=actors[Role.TECHNICIAN][1]).status_code
    record_property("actual", f"suggested '{ai['suggested_mineral']}'; no results -> {none}")
    assert ai["suggested_mineral"] == "Cassiterite (tin ore)" and none == 409


def test_FT_22_confidence_shown(flow, record_property):
    s = flow.register(); flow.xrf(s["id"])
    ai = flow.ai(s["id"])
    total = sum(ai["probabilities"].values())
    record_property("actual", f"confidence {ai['confidence']}%; candidates sum {total:.1f}")
    assert 0 <= ai["confidence"] <= 100 and abs(total - 100) < 1.0


def test_FT_23_anomaly_flags(flow, record_property):
    s = flow.register(); flow.xrf(s["id"], [{"element": "Sn", "concentration": 65, "unit": "%"}, {"element": "U", "concentration": 0.2, "unit": "%"},
                                            {"element": "As", "concentration": 1.5, "unit": "%"}])
    flagged = [a["code"] for a in flow.ai(s["id"])["anomalies"]]
    t = flow.register(); flow.xrf(t["id"])
    typical = flow.ai(t["id"])["anomalies"]
    record_property("actual", f"anomalous ore flags {flagged}; typical ore flags {typical or 'none'}")
    assert "RADIOACTIVE" in flagged and "TOXIC_ELEMENT" in flagged and typical == []


def test_FT_24_ai_label_everywhere(client, actors, flow, record_property):
    rep = flow.approved_report()
    mgr = actors[Role.MANAGER][1]
    api_label = rep["ai_analysis"]["label"]
    listed = client.get(f"/api/samples/{rep['sample_id']}/ai-analysis", headers=mgr).json()[0]["label"]
    pdf = pdf_text(client.get(f"/api/reports/{rep['id']}/pdf", headers=mgr).content)
    record_property("actual", f"report API '{api_label}'; sample AI list '{listed}'; PDF contains AI-assisted={'AI-assisted' in pdf}")
    assert api_label == listed == "AI-assisted" and "AI-assisted" in pdf


def test_FT_25_ai_never_approves_alone(client, actors, flow, record_property):
    mgr, tech = actors[Role.MANAGER][1], actors[Role.TECHNICIAN][1]
    _, rep = flow.submitted()
    a = client.post(f"/api/reports/{rep['id']}/review", json={"approve": True}, headers=mgr).status_code
    b = client.post(f"/api/reports/{rep['id']}/review", json={"approve": True, "ai_decision": "Overridden"}, headers=mgr).status_code
    t = client.post(f"/api/reports/{rep['id']}/review", json={"approve": True, "ai_decision": "Accepted"}, headers=tech).status_code
    c = client.post(f"/api/reports/{rep['id']}/review", json={"approve": True, "ai_decision": "Overridden", "final_mineral": "Cassiterite (high grade)"}, headers=mgr)
    record_property("actual", f"no decision {a}; override without mineral {b}; technician {t}; override with mineral {c.status_code} final='{c.json()['final_mineral']}'")
    assert a == 422 and b == 422 and t == 403 and c.status_code == 200 and c.json()["final_mineral"] == "Cassiterite (high grade)"


# ============================================================ FR-5 IoT
@pytest.fixture
def device(client, actors):
    r = client.post("/api/devices", json={"device_id": "XRF-LAB1-01", "name": "Olympus Vanta"}, headers=actors[Role.ADMIN][1])
    assert r.status_code == 201
    return r.json()


def test_FT_26_register_device(client, actors, device, db, record_property):
    stored = db.query(Device).filter_by(device_id="XRF-LAB1-01").one().secret_hash
    listed = client.get("/api/devices", headers=actors[Role.ADMIN][1]).json()[0]
    dup = client.post("/api/devices", json={"device_id": "XRF-LAB1-01", "name": "Dup"}, headers=actors[Role.ADMIN][1]).status_code
    mgr = client.post("/api/devices", json={"device_id": "XRF-9", "name": "X"}, headers=actors[Role.MANAGER][1]).status_code
    record_property("actual", f"key length {len(device['device_key'])}; stored as bcrypt={stored.startswith('$2')}; key in later list={'device_key' in listed}; duplicate {dup}; manager {mgr}")
    assert stored != device["device_key"] and stored.startswith("$2") and "device_key" not in listed and dup == 409 and mgr == 403


def test_FT_27_device_json_file_mqtt(client, flow, device, db, record_property):
    h = {"X-Device-Id": device["device_id"], "X-Device-Key": device["device_key"]}
    s1, s2, s3 = flow.register(), flow.register(), flow.register()
    a = client.post("/api/iot/ingest", json={"sample_code": s1["sample_code"], "measurements": CASSITERITE}, headers=h)
    b = client.post("/api/iot/ingest-file", data={"sample_code": s2["sample_code"]}, headers=h,
                    files={"file": ("export.csv", b"element,concentration,unit\nSn,70,%\n", "text/csv")})
    mq = handle_mqtt_message(db, f"oreconnect/devices/{device['device_id']}/results",
                             json.dumps({"device_key": device["device_key"], "sample_code": s3["sample_code"], "measurements": CASSITERITE}).encode())
    db.expire_all()
    seen = db.get(Device, device["id"]).last_seen_at
    record_property("actual", f"JSON {a.status_code} source={a.json().get('source')}; file {b.status_code} source={b.json().get('source')}; MQTT {mq}; last data {seen}")
    assert a.status_code == b.status_code == 201 and a.json()["source"] == b.json()["source"] == "Device" and mq["ok"] and seen is not None


def test_FT_28_unregistered_rejected(client, actors, flow, device, record_property):
    s = flow.register()
    body = {"sample_code": s["sample_code"], "measurements": CASSITERITE}
    a = client.post("/api/iot/ingest", json=body, headers={"X-Device-Id": "ROGUE", "X-Device-Key": "x"}).status_code
    b = client.post("/api/iot/ingest", json=body, headers={"X-Device-Id": device["device_id"], "X-Device-Key": "wrong"}).status_code
    client.patch(f"/api/devices/{device['id']}", json={"active": False}, headers=actors[Role.ADMIN][1])
    c = client.post("/api/iot/ingest", json=body, headers={"X-Device-Id": device["device_id"], "X-Device-Key": device["device_key"]}).status_code
    saved = client.get(f"/api/samples/{s['id']}/xrf", headers=actors[Role.MANAGER][1]).json()
    record_property("actual", f"unregistered {a}; wrong key {b}; deactivated {c}; result sets saved {len(saved)}")
    assert a == b == c == 401 and saved == []


# ============================================================ FR-6 reports
def test_FT_29_review_queue_and_once(client, actors, flow, record_property):
    mgr = actors[Role.MANAGER][1]
    _, rep = flow.submitted()
    queue = [r["id"] for r in client.get("/api/reports?status=Submitted", headers=mgr).json()]
    flow.approve(rep["id"])
    again = client.post(f"/api/reports/{rep['id']}/review", json={"approve": False, "comment": "late"}, headers=mgr).status_code
    record_property("actual", f"queue {queue}; second review {again}")
    assert queue == [rep["id"]] and again == 409


def test_FT_30_reject_needs_comment(client, actors, flow, record_property):
    mgr, tech = actors[Role.MANAGER][1], actors[Role.TECHNICIAN][1]
    s, rep = flow.submitted()
    codes = [client.post(f"/api/reports/{rep['id']}/review", json={"approve": False, "comment": c}, headers=mgr).status_code for c in (None, "   ")]
    ok = client.post(f"/api/reports/{rep['id']}/review", json={"approve": False, "comment": "Fe value looks wrong, re-run"}, headers=mgr).json()
    sample_status = client.get(f"/api/samples/{s['id']}", headers=tech).json()["status"]
    record_property("actual", f"no comment {codes[0]}; spaces {codes[1]}; with comment -> {ok['status']} '{ok['review_comment']}'; sample now {sample_status}")
    assert codes == [422, 422] and ok["status"] == "Rejected" and sample_status == "Rejected"


def test_FT_31_approval_number_qr_pdf(client, actors, flow, record_property):
    numbers = [flow.approved_report() for _ in range(5)]
    last = numbers[-1]
    mgr = actors[Role.MANAGER][1]
    pdf = pdf_text(client.get(f"/api/reports/{last['id']}/pdf", headers=mgr).content)
    qr = client.get(f"/api/reports/{last['id']}/qr.png", headers=mgr)
    has = {k: (k in pdf) for k in (last["report_number"], "AI-assisted", "does not guarantee mineral purity", "Sn")}
    record_property("actual", f"{len({n['report_number'] for n in numbers})} unique numbers; QR PNG {qr.content[:4]!r}; PDF contains {has}")
    assert len({n["report_number"] for n in numbers}) == 5 and qr.content[:8] == b"\x89PNG\r\n\x1a\n" and all(has.values())


def test_FT_32_public_verification(client, actors, flow, record_property):
    valid = flow.approved_report()
    revoked = flow.approved_report()
    client.post(f"/api/reports/{revoked['id']}/revoke", json={"reason": "Mix-up"}, headers=actors[Role.MANAGER][1])
    qr_png = client.get(f"/api/reports/{valid['id']}/qr.png", headers=actors[Role.MANAGER][1]).content
    decoded, _, _ = cv2.QRCodeDetector().detectAndDecode(cv2.imdecode(np.frombuffer(qr_png, np.uint8), cv2.IMREAD_GRAYSCALE))
    scanned = client.get("/api/verify/" + decoded.rsplit("/", 1)[-1]).json()["status"]
    res = {
        "valid": client.get(f"/api/verify/{valid['report_number']}").json()["status"],
        "revoked": client.get(f"/api/verify/{revoked['report_number']}").json()["status"],
        "unknown": client.get("/api/verify/OCR-2026-AAAAAAAA").json()["status"],
        "lower case": client.get(f"/api/verify/{valid['report_number'].lower()}").json()["status"],
        "SQL text": client.get("/api/verify/' OR 1=1 --").json()["status"],
    }
    record_property("actual", f"{res}; QR decodes to {decoded} -> {scanned} (no login used)")
    assert res == {"valid": "Valid", "revoked": "Revoked", "unknown": "Not Found", "lower case": "Valid", "SQL text": "Not Found"} and scanned == "Valid"


# ============================================================ FR-7 marketplace
def listing(report_id=None, **over):
    b = {"mineral_type": "Cassiterite", "quantity_tonnes": 20, "grade_percent": 71.5, "location": "Rutsiro", "price_usd_per_tonne": 18500, "report_id": report_id}
    b.update(over)
    return b


def test_FT_33_listing_publish_rules(client, actors, flow, make_user, login, record_property):
    comp, mgr = actors[Role.COMPANY][1], actors[Role.MANAGER][1]
    draft = client.post("/api/listings", json=listing(), headers=comp).json()
    no_report = client.post(f"/api/listings/{draft['id']}/publish", headers=comp).status_code
    _, unapproved = flow.submitted()
    unapproved_c = client.post("/api/listings", json=listing(unapproved["id"]), headers=comp).status_code
    approved = flow.approved_report()
    other = login(make_user(Role.COMPANY))
    other_c = client.post("/api/listings", json=listing(approved["id"]), headers=other).status_code
    revoked = flow.approved_report()
    client.post(f"/api/reports/{revoked['id']}/revoke", json={"reason": "x-x"}, headers=mgr)
    revoked_c = client.post("/api/listings", json=listing(revoked["id"]), headers=comp).status_code
    good = client.post("/api/listings", json=listing(approved["id"]), headers=comp).json()
    pub = client.post(f"/api/listings/{good['id']}/publish", headers=comp).json()
    record_property("actual", f"draft status {draft['status']}; publish without report {no_report}; unapproved {unapproved_c}; other company's {other_c}; revoked {revoked_c}; approved -> {pub['status']}")
    assert draft["status"] == "Draft" and no_report == unapproved_c == other_c == revoked_c == 422 and pub["status"] == "Published"


def test_FT_34_search_filters(client, actors, flow, record_property):
    comp, buyer = actors[Role.COMPANY][1], actors[Role.BUYER][1]

    def publish(**over):
        rep = flow.approved_report()
        l = client.post("/api/listings", json=listing(rep["id"], **over), headers=comp).json()
        return client.post(f"/api/listings/{l['id']}/publish", headers=comp).json()["id"]

    a = publish(mineral_type="Cassiterite", grade_percent=72, quantity_tonnes=20, location="Rutsiro")
    b = publish(mineral_type="Coltan", grade_percent=30, quantity_tonnes=5, location="Rubavu")
    c = publish(mineral_type="Cassiterite", grade_percent=60, quantity_tonnes=100, location="Ngororero")
    client.post("/api/listings", json=listing(), headers=comp)  # a draft that must never show
    ids = lambda **p: sorted(x["id"] for x in client.get("/api/listings", params=p, headers=buyer).json())
    res = {"all": ids(), "mineral": ids(mineral_type="cassiterite"), "min_grade 65": ids(min_grade=65), "max_grade 35": ids(max_grade=35),
           "qty 10-50": ids(min_quantity=10, max_quantity=50), "location rub": ids(location="rub"),
           "combined": ids(mineral_type="Cassiterite", location="Ngororero")}
    bad = client.get("/api/listings", params={"min_grade": 500}, headers=buyer).status_code
    record_property("actual", f"{res}; grade 500 -> {bad}")
    assert res == {"all": [a, b, c], "mineral": [a, c], "min_grade 65": [a], "max_grade 35": [b], "qty 10-50": [a],
                   "location rub": [b], "combined": [c]} and bad == 422


def test_FT_35_buyer_views_report(client, actors, flow, record_property):
    comp, buyer = actors[Role.COMPANY][1], actors[Role.BUYER][1]
    rep = flow.approved_report()
    l = client.post("/api/listings", json=listing(rep["id"]), headers=comp).json()
    client.post(f"/api/listings/{l['id']}/publish", headers=comp)
    a = client.get(f"/api/reports/{rep['id']}", headers=buyer).status_code
    b = client.get(f"/api/reports/{rep['id']}/pdf", headers=buyer).status_code
    other = flow.approved_report()
    c = client.get(f"/api/reports/{other['id']}", headers=buyer).status_code
    record_property("actual", f"report behind listing {a}; its PDF {b}; report not behind a listing {c}")
    assert a == b == 200 and c == 404


def test_FT_36_enquiries(client, actors, flow, make_user, login, record_property):
    comp, buyer = actors[Role.COMPANY][1], actors[Role.BUYER][1]
    rep = flow.approved_report()
    l = client.post("/api/listings", json=listing(rep["id"]), headers=comp).json()
    client.post(f"/api/listings/{l['id']}/publish", headers=comp)
    sent = client.post(f"/api/listings/{l['id']}/enquiries", json={"message": "Interested in 10 t, FOB Kigali?", "quantity_tonnes": 10}, headers=buyer).status_code
    seller_sees = client.get("/api/enquiries", headers=comp).json()
    short = client.post(f"/api/listings/{l['id']}/enquiries", json={"message": "hi"}, headers=buyer).status_code
    draft = client.post("/api/listings", json=listing(), headers=comp).json()
    on_draft = client.post(f"/api/listings/{draft['id']}/enquiries", json={"message": "Is this available?"}, headers=buyer).status_code
    other = client.get("/api/enquiries", headers=login(make_user(Role.COMPANY))).json()
    record_property("actual", f"sent {sent}; seller sees {len(seller_sees)} with buyer email={bool(seller_sees[0]['buyer_email'])}; 2-char message {short}; on draft {on_draft}; other seller sees {len(other)}")
    assert sent == 201 and len(seller_sees) == 1 and short == 422 and on_draft == 404 and other == []
