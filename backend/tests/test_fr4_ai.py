"""FR-4 AI-Based Mineral Analysis."""
import pytest

from app.ai.classifier import AI_LABEL, get_classifier
from app.models import Role
from app.services.xrf import Measurement

fr = pytest.mark.fr


def m(**pct):
    return [Measurement(el, v, "%") for el, v in pct.items()]


@fr("FR-4.1")
@pytest.mark.parametrize("composition,expected", [
    (dict(Sn=70, Fe=2, Si=4), "Cassiterite (tin ore)"),
    (dict(Ta=30, Nb=22, Fe=8, Mn=6), "Coltan (columbite-tantalite)"),
    (dict(W=52, Fe=10, Mn=7), "Wolframite (tungsten ore)"),
    (dict(Fe=62, Si=4, Al=1.5), "Hematite (iron ore)"),
    (dict(Li=3.1, Al=13.5, Si=29), "Spodumene (lithium ore)"),
    (dict(Be=4.2, Al=8.5, Si=30), "Beryl"),
    (dict(Si=40, Au=0.003, Fe=2, S=1), "Gold-bearing quartz"),
])
def test_classifier_suggests_expected_mineral(composition, expected):
    assert get_classifier().predict(m(**composition)).suggested_mineral == expected


@fr("FR-4.1")
def test_ppm_values_are_converted():
    # Au 30 ppm = 0.003 %
    ms = [Measurement("Si", 40, "%"), Measurement("Au", 30, "ppm"), Measurement("Fe", 2, "%"), Measurement("S", 1, "%")]
    assert get_classifier().predict(ms).suggested_mineral == "Gold-bearing quartz"


@fr("FR-4.1")
def test_api_runs_ai_on_latest_results(client, flow):
    s = flow.register()
    flow.xrf(s["id"])
    ai = flow.ai(s["id"])
    assert ai["suggested_mineral"] == "Cassiterite (tin ore)" and ai["sample_id"] == s["id"]


@fr("FR-4.1")
def test_ai_needs_xrf_results(client, actors, flow):
    s = flow.register()
    assert client.post(f"/api/samples/{s['id']}/ai-analysis", headers=actors[Role.TECHNICIAN][1]).status_code == 409


@fr("FR-4.2")
def test_confidence_between_0_and_100(client, flow):
    s = flow.register()
    flow.xrf(s["id"])
    ai = flow.ai(s["id"])
    assert 0 <= ai["confidence"] <= 100
    assert abs(sum(ai["probabilities"].values()) - 100) < 1.0


@fr("FR-4.3")
def test_flags_radioactive_and_toxic_elements():
    p = get_classifier().predict(m(Sn=65, Fe=2, Si=4, U=0.2, As=1.5))
    codes = {a["code"] for a in p.anomalies}
    assert {"RADIOACTIVE", "TOXIC_ELEMENT"} <= codes


@fr("FR-4.3")
def test_flags_sum_over_100():
    p = get_classifier().predict(m(Sn=78, Fe=20, Si=10))
    assert any(a["code"] == "SUM_OVER_100" for a in p.anomalies)


@fr("FR-4.3")
def test_flags_unusual_pattern():
    p = get_classifier().predict(m(Cu=30, Zn=25, Pb=1.5))
    codes = {a["code"] for a in p.anomalies}
    assert "UNUSUAL_PATTERN" in codes


@fr("FR-4.3")
def test_typical_sample_has_no_flags():
    assert get_classifier().predict(m(Sn=70, Fe=2, Si=4)).anomalies == []


@fr("FR-4.4")
def test_every_ai_output_labelled(client, actors, flow):
    s = flow.register()
    flow.xrf(s["id"])
    assert flow.ai(s["id"])["label"] == AI_LABEL == "AI-assisted"
    listed = client.get(f"/api/samples/{s['id']}/ai-analysis", headers=actors[Role.MANAGER][1]).json()
    assert all(a["label"] == "AI-assisted" for a in listed)


@fr("FR-4.5")
def test_ai_output_starts_pending_and_does_not_change_sample(client, actors, flow):
    s = flow.register()
    flow.xrf(s["id"])
    ai = flow.ai(s["id"])
    assert ai["decision"] == "Pending" and ai["final_mineral"] is None
    assert client.get(f"/api/samples/{s['id']}", headers=actors[Role.MANAGER][1]).json()["status"] == "Analysed"


@fr("FR-4.5")
def test_approval_requires_manager_decision_on_ai(client, actors, flow):
    s = flow.register()
    flow.xrf(s["id"])
    flow.ai(s["id"])
    rep = flow.submit(s["id"])
    mgr = actors[Role.MANAGER][1]
    r = client.post(f"/api/reports/{rep['id']}/review", json={"approve": True}, headers=mgr)
    assert r.status_code == 422
    r = client.post(f"/api/reports/{rep['id']}/review", json={"approve": True, "ai_decision": "Overridden"}, headers=mgr)
    assert r.status_code == 422  # override needs a mineral
    r = client.post(f"/api/reports/{rep['id']}/review",
                    json={"approve": True, "ai_decision": "Overridden", "final_mineral": "Cassiterite (high grade)"},
                    headers=mgr)
    assert r.status_code == 200
    assert r.json()["final_mineral"] == "Cassiterite (high grade)"
    assert r.json()["ai_analysis"]["decision"] == "Overridden"


@fr("FR-4.5")
def test_technician_cannot_approve(client, actors, flow):
    s = flow.register()
    flow.xrf(s["id"])
    flow.ai(s["id"])
    rep = flow.submit(s["id"])
    r = client.post(f"/api/reports/{rep['id']}/review", json={"approve": True, "ai_decision": "Accepted"},
                    headers=actors[Role.TECHNICIAN][1])
    assert r.status_code == 403
