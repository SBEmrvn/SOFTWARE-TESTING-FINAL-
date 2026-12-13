"""FR-2 Sample Management and FR-3 XRF Analysis Management."""
import io

import pytest
from openpyxl import Workbook

from app.models import Role
from app.services.xrf import XRFValidationError, parse_file, validate_rows
from conftest import CASSITERITE, sample_payload

fr = pytest.mark.fr


# ---------- FR-2 ----------
@fr("FR-2.1")
def test_technician_registers_sample(client, actors):
    r = client.post("/api/samples", json=sample_payload(), headers=actors[Role.TECHNICIAN][1])
    assert r.status_code == 201
    body = r.json()
    for k in ("client_name", "source_location", "date_received", "weight_kg", "sample_type"):
        assert body[k] == sample_payload()[k]


@fr("FR-2.1")
@pytest.mark.parametrize("field,value", [
    ("client_name", ""), ("source_location", None), ("weight_kg", 0), ("weight_kg", -3),
    ("weight_kg", "heavy"), ("date_received", "2999-01-01"), ("date_received", "not-a-date"), ("sample_type", ""),
])
def test_sample_registration_validates_fields(client, actors, field, value):
    p = sample_payload()
    p[field] = value
    assert client.post("/api/samples", json=p, headers=actors[Role.TECHNICIAN][1]).status_code == 422


@fr("FR-2.1")
def test_sample_client_company_must_be_mining_company(client, actors):
    buyer = actors[Role.BUYER][0]
    r = client.post("/api/samples", json=sample_payload(buyer.id), headers=actors[Role.TECHNICIAN][1])
    assert r.status_code == 422


@fr("FR-2.2")
def test_each_sample_gets_unique_id(client, actors):
    codes = {client.post("/api/samples", json=sample_payload(), headers=actors[Role.TECHNICIAN][1]).json()["sample_code"]
             for _ in range(15)}
    assert len(codes) == 15
    assert all(c.startswith("OC-2026-") for c in codes)


@fr("FR-2.2")
def test_sample_id_cannot_be_set_by_client(client, actors):
    r = client.post("/api/samples", json=sample_payload(sample_code="HACK-1"), headers=actors[Role.TECHNICIAN][1])
    assert r.json()["sample_code"] != "HACK-1"


@fr("FR-2.3")
def test_status_lifecycle_received_to_approved(client, actors, flow):
    def status():
        return client.get(f"/api/samples/{s['id']}", headers=actors[Role.MANAGER][1]).json()["status"]

    s = flow.register()
    assert s["status"] == "Received"
    flow.xrf(s["id"])
    assert status() == "Analysed"
    flow.ai(s["id"])
    rep = flow.submit(s["id"])
    assert status() == "Under Review"
    flow.approve(rep["id"])
    assert status() == "Approved"


@fr("FR-2.3")
def test_cannot_submit_sample_without_results(client, actors, flow):
    s = flow.register()
    r = client.post(f"/api/samples/{s['id']}/reports", json={}, headers=actors[Role.TECHNICIAN][1])
    assert r.status_code == 409


@fr("FR-2.3")
def test_status_filter(client, actors, flow):
    flow.register()
    s2 = flow.register()
    flow.xrf(s2["id"])
    r = client.get("/api/samples?status=Analysed", headers=actors[Role.MANAGER][1]).json()
    assert [x["id"] for x in r] == [s2["id"]]


# ---------- FR-3 ----------
@fr("FR-3.1")
def test_manual_entry_saves_results(client, flow):
    s = flow.register()
    rs = flow.xrf(s["id"])
    assert rs["source"] == "Manual" and len(rs["measurements"]) == 4
    assert {"element": "Ta", "concentration": 3000.0, "unit": "ppm"} in rs["measurements"]


@fr("FR-3.1")
def test_element_symbol_is_normalised(client, flow):
    s = flow.register()
    rs = flow.xrf(s["id"], [{"element": "sn", "concentration": "70", "unit": "WT%"}])
    assert rs["measurements"] == [{"element": "Sn", "concentration": 70.0, "unit": "%"}]


def _csv(text: str) -> tuple:
    return ("results.csv", io.BytesIO(text.encode()), "text/csv")


@fr("FR-3.2")
def test_import_csv(client, actors, flow):
    s = flow.register()
    r = client.post(f"/api/samples/{s['id']}/xrf/import", headers=actors[Role.TECHNICIAN][1],
                    files={"file": _csv("Element,Concentration,Unit\nSn,70.2,%\nFe,1.1,%\n")})
    assert r.status_code == 201 and r.json()["source"] == "File import" and r.json()["file_name"] == "results.csv"
    assert len(r.json()["measurements"]) == 2


@fr("FR-3.2")
def test_import_excel(client, actors, flow):
    wb = Workbook()
    ws = wb.active
    ws.append(["element", "concentration", "unit"])
    ws.append(["W", 55.0, "%"])
    ws.append(["Mn", 8, "%"])
    buf = io.BytesIO()
    wb.save(buf)
    s = flow.register()
    r = client.post(f"/api/samples/{s['id']}/xrf/import", headers=actors[Role.TECHNICIAN][1],
                    files={"file": ("xrf.xlsx", buf.getvalue(),
                                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")})
    assert r.status_code == 201 and len(r.json()["measurements"]) == 2


@fr("FR-3.2")
@pytest.mark.parametrize("name,content", [
    ("data.txt", b"element,concentration,unit\nSn,1,%"),
    ("data.csv", b""),
    ("data.csv", b"el,conc\nSn,1"),
    ("data.xlsx", b"not really excel"),
])
def test_import_rejects_bad_files(client, actors, flow, name, content):
    s = flow.register()
    r = client.post(f"/api/samples/{s['id']}/xrf/import", headers=actors[Role.TECHNICIAN][1],
                    files={"file": (name, content, "application/octet-stream")})
    assert r.status_code == 422


@fr("FR-3.3")
def test_result_set_linked_to_exactly_one_sample(client, actors, flow):
    s1, s2 = flow.register(), flow.register()
    rs = flow.xrf(s1["id"])
    assert rs["sample_id"] == s1["id"]
    h = actors[Role.MANAGER][1]
    assert len(client.get(f"/api/samples/{s1['id']}/xrf", headers=h).json()) == 1
    assert client.get(f"/api/samples/{s2['id']}/xrf", headers=h).json() == []


@fr("FR-3.3")
def test_results_for_unknown_sample_rejected(client, actors):
    r = client.post("/api/samples/9999/xrf", json={"measurements": CASSITERITE}, headers=actors[Role.TECHNICIAN][1])
    assert r.status_code == 404


@fr("FR-3.3")
def test_results_cannot_be_added_while_under_review(client, actors, flow):
    s = flow.register()
    flow.xrf(s["id"])
    flow.ai(s["id"])
    flow.submit(s["id"])
    r = client.post(f"/api/samples/{s['id']}/xrf", json={"measurements": CASSITERITE},
                    headers=actors[Role.TECHNICIAN][1])
    assert r.status_code == 422


@fr("FR-3.4")
@pytest.mark.parametrize("row,expected", [
    ({"element": "Xx", "concentration": 1, "unit": "%"}, "not a known element"),
    ({"element": "Sn", "concentration": -1, "unit": "%"}, "must not be negative"),
    ({"element": "Sn", "concentration": "abc", "unit": "%"}, "not a number"),
    ({"element": "Sn", "concentration": "NaN", "unit": "%"}, "not a number"),
    ({"element": "Sn", "concentration": 1, "unit": ""}, "missing unit"),
    ({"element": "", "concentration": 1, "unit": "%"}, "missing element"),
    ({"element": "Sn", "concentration": None, "unit": "%"}, "missing concentration"),
    ({"element": "Sn", "concentration": 1, "unit": "g"}, "must be % or ppm"),
    ({"element": "Sn", "concentration": 120, "unit": "%"}, "above 100%"),
])
def test_validation_rules(row, expected):
    with pytest.raises(XRFValidationError) as e:
        validate_rows([row])
    assert expected in str(e.value)


@fr("FR-3.4")
def test_validation_rejects_duplicates_and_empty():
    with pytest.raises(XRFValidationError):
        validate_rows([])
    with pytest.raises(XRFValidationError, match="more than once"):
        validate_rows([{"element": "Fe", "concentration": 1, "unit": "%"}, {"element": "fe", "concentration": 2, "unit": "%"}])


@fr("FR-3.4")
def test_validation_accepts_zero_and_boundaries():
    ms = validate_rows([{"element": "Au", "concentration": 0, "unit": "ppm"}, {"element": "Fe", "concentration": 100, "unit": "%"}])
    assert len(ms) == 2


@fr("FR-3.4")
def test_invalid_data_is_not_saved(client, actors, flow):
    s = flow.register()
    rows = [{"element": "Sn", "concentration": 70, "unit": "%"}, {"element": "Zz", "concentration": -2, "unit": "%"}]
    r = client.post(f"/api/samples/{s['id']}/xrf", json={"measurements": rows}, headers=actors[Role.TECHNICIAN][1])
    assert r.status_code == 422
    assert len(r.json()["detail"]["errors"]) == 2
    assert client.get(f"/api/samples/{s['id']}/xrf", headers=actors[Role.MANAGER][1]).json() == []
    assert client.get(f"/api/samples/{s['id']}", headers=actors[Role.MANAGER][1]).json()["status"] == "Received"


@fr("FR-3.4")
def test_parse_file_reports_missing_cells():
    rows = parse_file("x.csv", b"element,concentration,unit\nSn,,%\n")
    with pytest.raises(XRFValidationError, match="missing concentration"):
        validate_rows(rows)
