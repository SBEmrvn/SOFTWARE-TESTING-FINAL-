"""Integration tests IT-01 .. IT-08 (testing plan section 8), in bottom-up order:
data layer -> XRF service -> AI -> IoT gateway -> report generator -> marketplace.
IT-09 (React client) and IT-10 (database stopped) are executed manually and recorded in results/manual.json.
"""
import io
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import cv2
import httpx
import numpy as np
import pytest
from pypdf import PdfReader
from sqlalchemy.exc import IntegrityError

from app.config import get_settings
from app.iot.gateway import handle_mqtt_message
from app.models import AIAnalysis, AnalysisReport, Role, Sample, SampleStatus, XRFResultSet
from conftest import CASSITERITE, PASSWORD, peek, sample_payload


# ------------------------------------------------------------------ level 1: API <-> PostgreSQL
def test_IT_01_transactions_and_constraints(db, make_user, record_property):
    tech = make_user(Role.TECHNICIAN)
    ok = Sample(sample_code="OC-2026-900001", client_name="Kivu", source_location="Rutsiro", date_received=date(2026, 10, 1),
                weight_kg=2.5, sample_type="Raw ore", status=SampleStatus.RECEIVED, registered_by_id=tech.id)
    db.add(ok); db.commit()
    bad = Sample(sample_code="OC-2026-900002", client_name="Kivu", source_location="Rutsiro", date_received=date(2026, 10, 1),
                 weight_kg=-5, sample_type="Raw ore", status=SampleStatus.RECEIVED, registered_by_id=tech.id)
    rejected = False
    try:
        db.add(bad); db.commit()
    except IntegrityError:
        db.rollback(); rejected = True
    stored = peek(lambda s: [(x.sample_code, x.weight_kg) for x in s.query(Sample).order_by(Sample.id)])
    record_property("actual", f"valid row committed; weight -5 written directly to the database rejected={rejected}; rows now {stored}")
    assert rejected and stored == [("OC-2026-900001", 2.5)]


def test_IT_02_parallel_registrations(live_server, make_user, record_property):
    tech = make_user(Role.TECHNICIAN)
    token = httpx.post(f"{live_server}/api/auth/login", json={"email": tech.email, "password": PASSWORD}).json()["access_token"]
    h = {"Authorization": f"Bearer {token}"}

    def register(i):
        return httpx.post(f"{live_server}/api/samples", json=sample_payload(client_name=f"Client {i}"), headers=h, timeout=30)

    with ThreadPoolExecutor(max_workers=20) as pool:
        responses = list(pool.map(register, range(20)))
    codes = [r.json()["sample_code"] for r in responses if r.status_code == 201]
    record_property("actual", f"{sum(r.status_code == 201 for r in responses)}/20 created; {len(set(codes))} distinct IDs; e.g. {sorted(codes)[:2]}")
    assert len(codes) == 20 and len(set(codes)) == 20


# ------------------------------------------------------------------ level 2: XRF service <-> sample
def test_IT_03_results_change_status(client, actors, flow, record_property):
    s = flow.register()
    rs = flow.xrf(s["id"])
    row_status = peek(lambda x: x.get(Sample, s["id"]).status)
    record_property("actual", f"result set {rs['id']} linked to sample {rs['sample_id']}; sample status in database: {row_status.value}")
    assert rs["sample_id"] == s["id"] and row_status == SampleStatus.ANALYSED


# ------------------------------------------------------------------ level 3: AI <-> stored results
def test_IT_04_ai_reads_latest_set(client, actors, flow, record_property):
    tech, mgr = actors[Role.TECHNICIAN][1], actors[Role.MANAGER][1]
    s, rep = flow.submitted()
    client.post(f"/api/reports/{rep['id']}/review", json={"approve": False, "comment": "re-run as gold ore"}, headers=mgr)
    latest = flow.xrf(s["id"], [{"element": "Si", "concentration": 40, "unit": "%"}, {"element": "Au", "concentration": 30, "unit": "ppm"},
                                {"element": "Fe", "concentration": 2, "unit": "%"}, {"element": "S", "concentration": 1, "unit": "%"}])
    ai = flow.ai(s["id"])
    record_property("actual", f"latest result set {latest['id']}; AI used set {ai['result_set_id']}; suggestion '{ai['suggested_mineral']}'")
    assert ai["result_set_id"] == latest["id"] and ai["suggested_mineral"] == "Gold-bearing quartz"


# ------------------------------------------------------------------ level 4: IoT gateway <-> devices <-> samples
def test_IT_05_gateway_shared_path(client, actors, flow, db, record_property):
    dev = client.post("/api/devices", json={"device_id": "XRF-IT-05", "name": "Gateway test"}, headers=actors[Role.ADMIN][1]).json()
    s = flow.register()
    before = peek(lambda x: x.query(XRFResultSet).count())
    rogue_mqtt = handle_mqtt_message(db, "oreconnect/devices/ROGUE/results",
                                     json.dumps({"device_key": "x", "sample_code": s["sample_code"], "measurements": CASSITERITE}).encode())
    rogue_http = client.post("/api/iot/ingest", json={"sample_code": s["sample_code"], "measurements": CASSITERITE},
                             headers={"X-Device-Id": "ROGUE", "X-Device-Key": "x"}).status_code
    after_rogue = peek(lambda x: x.query(XRFResultSet).count())
    good = handle_mqtt_message(db, f"oreconnect/devices/{dev['device_id']}/results",
                               json.dumps({"device_key": dev["device_key"], "sample_code": s["sample_code"], "measurements": CASSITERITE}).encode())
    saved_source = peek(lambda x: x.query(XRFResultSet).order_by(XRFResultSet.id.desc()).first().source.value)
    record_property("actual", f"rogue MQTT {rogue_mqtt}; rogue HTTP {rogue_http}; result sets {before}->{after_rogue}; valid MQTT {good}, saved source={saved_source}")
    assert not rogue_mqtt["ok"] and rogue_http == 401 and before == after_rogue == 0 and good["ok"] and saved_source == "Device"


# ------------------------------------------------------------------ level 5: review workflow <-> report generator <-> QR
def test_IT_06_approval_number_qr_pdf(client, actors, flow, record_property):
    mgr = actors[Role.MANAGER][1]
    rep = flow.approved_report()
    stored = peek(lambda x: x.get(AnalysisReport, rep["id"]).report_number)
    png = client.get(f"/api/reports/{rep['id']}/qr.png", headers=mgr).content
    decoded, _, _ = cv2.QRCodeDetector().detectAndDecode(cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_GRAYSCALE))
    expected_url = f"{get_settings().public_base_url.rstrip('/')}/verify/{stored}"
    text = " ".join(p.extract_text() for p in PdfReader(io.BytesIO(client.get(f"/api/reports/{rep['id']}/pdf", headers=mgr).content)).pages)
    sample_code = rep["sample"]["sample_code"]
    record_property("actual", f"stored number {stored}; QR decodes to {decoded}; PDF has number={stored in text}, sample code={sample_code in text}")
    assert stored == rep["report_number"] and decoded == expected_url and stored in text and sample_code in text


# ------------------------------------------------------------------ level 6: reports <-> public verification <-> marketplace
def test_IT_07_revocation_reaches_public_page(client, actors, flow, record_property):
    rep = flow.approved_report()
    before = client.get(f"/api/verify/{rep['report_number']}").json()["status"]
    client.post(f"/api/reports/{rep['id']}/revoke", json={"reason": "Sample mix-up"}, headers=actors[Role.MANAGER][1])
    after = client.get(f"/api/verify/{rep['report_number']}").json()["status"]
    record_property("actual", f"verification before revoke: {before}; after: {after} (same running app, no restart)")
    assert before == "Valid" and after == "Revoked"


def test_IT_08_revocation_hides_listing(client, actors, flow, record_property):
    comp, buyer, mgr = actors[Role.COMPANY][1], actors[Role.BUYER][1], actors[Role.MANAGER][1]
    rep = flow.approved_report()
    l = client.post("/api/listings", json={"mineral_type": "Cassiterite", "quantity_tonnes": 20, "grade_percent": 71, "location": "Rutsiro",
                                           "price_usd_per_tonne": 18000, "report_id": rep["id"]}, headers=comp).json()
    client.post(f"/api/listings/{l['id']}/publish", headers=comp)
    before = len(client.get("/api/listings", headers=buyer).json())
    client.post(f"/api/reports/{rep['id']}/revoke", json={"reason": "Sample mix-up"}, headers=mgr)
    after = len(client.get("/api/listings", headers=buyer).json())
    detail = client.get(f"/api/listings/{l['id']}", headers=buyer).status_code
    republish = client.post(f"/api/listings/{l['id']}/publish", headers=comp).status_code
    record_property("actual", f"buyer search before {before}, after {after}; buyer opens listing {detail}; re-publish {republish}")
    assert before == 1 and after == 0 and detail == 404 and republish == 422
