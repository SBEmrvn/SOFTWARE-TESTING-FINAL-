"""FR-6 Mineral Verification and Reporting."""
import re

import pytest

from app.models import Role

fr = pytest.mark.fr


def submitted(flow):
    s = flow.register()
    flow.xrf(s["id"])
    flow.ai(s["id"])
    return s, flow.submit(s["id"])


@fr("FR-6.1")
def test_manager_sees_submitted_reports(client, actors, flow):
    _, rep = submitted(flow)
    listed = client.get("/api/reports?status=Submitted", headers=actors[Role.MANAGER][1]).json()
    assert [r["id"] for r in listed] == [rep["id"]]
    detail = client.get(f"/api/reports/{rep['id']}", headers=actors[Role.MANAGER][1]).json()
    assert detail["result_set"]["measurements"] and detail["ai_analysis"]["label"] == "AI-assisted"


@fr("FR-6.1")
def test_report_can_only_be_reviewed_once(client, actors, flow):
    _, rep = submitted(flow)
    flow.approve(rep["id"])
    r = client.post(f"/api/reports/{rep['id']}/review", json={"approve": False, "comment": "late"},
                    headers=actors[Role.MANAGER][1])
    assert r.status_code == 409


@fr("FR-6.2")
@pytest.mark.parametrize("comment", [None, "", "   "])
def test_rejection_requires_comment(client, actors, flow, comment):
    _, rep = submitted(flow)
    r = client.post(f"/api/reports/{rep['id']}/review", json={"approve": False, "comment": comment},
                    headers=actors[Role.MANAGER][1])
    assert r.status_code == 422


@fr("FR-6.2")
def test_rejection_returns_to_technician(client, actors, flow):
    s, rep = submitted(flow)
    r = client.post(f"/api/reports/{rep['id']}/review", json={"approve": False, "comment": "Fe value looks wrong, re-run"},
                    headers=actors[Role.MANAGER][1])
    assert r.status_code == 200
    assert r.json()["status"] == "Rejected" and r.json()["review_comment"] == "Fe value looks wrong, re-run"
    assert r.json()["report_number"] is None
    tech = actors[Role.TECHNICIAN][1]
    assert client.get(f"/api/samples/{s['id']}", headers=tech).json()["status"] == "Rejected"
    # Technician can correct and resubmit.
    flow.xrf(s["id"])
    flow.ai(s["id"])
    rep2 = flow.submit(s["id"])
    assert rep2["id"] != rep["id"]


@fr("FR-6.3")
def test_approval_generates_unique_number_and_qr(client, actors, flow):
    numbers = set()
    for _ in range(5):
        rep = flow.approved_report()
        assert re.fullmatch(r"OCR-\d{4}-[A-Z2-9]{8}", rep["report_number"])
        assert rep["verification_url"].endswith(f"/verify/{rep['report_number']}")
        numbers.add(rep["report_number"])
    assert len(numbers) == 5
    qr = client.get(f"/api/reports/{rep['id']}/qr.png", headers=actors[Role.MANAGER][1])
    assert qr.status_code == 200 and qr.content[:8] == b"\x89PNG\r\n\x1a\n"


@fr("FR-6.3")
def test_pdf_generated_for_approved_report(client, actors, flow):
    rep = flow.approved_report()
    r = client.get(f"/api/reports/{rep['id']}/pdf", headers=actors[Role.MANAGER][1])
    assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"
    assert r.content.startswith(b"%PDF")


@fr("FR-6.3")
def test_no_pdf_before_approval(client, actors, flow):
    _, rep = submitted(flow)
    assert client.get(f"/api/reports/{rep['id']}/pdf", headers=actors[Role.MANAGER][1]).status_code == 409


@fr("FR-6.3")
def test_company_sees_only_own_approved_reports(client, actors, flow, make_user, login):
    rep = flow.approved_report()
    owner = actors[Role.COMPANY][1]
    assert [r["id"] for r in client.get("/api/reports", headers=owner).json()] == [rep["id"]]
    other = login(make_user(Role.COMPANY))
    assert client.get("/api/reports", headers=other).json() == []
    assert client.get(f"/api/reports/{rep['id']}", headers=other).status_code == 404


@fr("FR-6.4")
def test_verify_valid_without_login(client, flow):
    rep = flow.approved_report()
    r = client.get(f"/api/verify/{rep['report_number']}")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "Valid" and body["mineral"] == "Cassiterite (tin ore)"
    assert client.get(f"/api/verify/{rep['report_number'].lower()}").json()["status"] == "Valid"


@fr("FR-6.4")
@pytest.mark.parametrize("number", ["OCR-2026-AAAAAAAA", "nothing", "' OR 1=1 --", "x" * 100])
def test_verify_not_found(client, number):
    r = client.get(f"/api/verify/{number}")
    assert r.status_code == 200 and r.json()["status"] == "Not Found"


@fr("FR-6.4")
def test_verify_revoked(client, actors, flow):
    rep = flow.approved_report()
    r = client.post(f"/api/reports/{rep['id']}/revoke", json={"reason": "Sample mix-up"}, headers=actors[Role.MANAGER][1])
    assert r.status_code == 200
    body = client.get(f"/api/verify/{rep['report_number']}").json()
    assert body["status"] == "Revoked" and body["mineral"] is None


@fr("FR-6.4")
def test_rejected_report_is_not_verifiable(client, actors, flow):
    _, rep = submitted(flow)
    client.post(f"/api/reports/{rep['id']}/review", json={"approve": False, "comment": "redo"},
                headers=actors[Role.MANAGER][1])
    # Rejected reports never receive a number, so there is nothing to verify.
    assert client.get(f"/api/reports/{rep['id']}", headers=actors[Role.MANAGER][1]).json()["report_number"] is None
