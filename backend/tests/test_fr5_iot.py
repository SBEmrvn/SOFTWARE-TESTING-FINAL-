"""FR-5 IoT Equipment Integration."""
import json

import pytest

from app.iot.gateway import handle_mqtt_message
from app.models import Device, Role
from conftest import CASSITERITE

fr = pytest.mark.fr


@pytest.fixture
def device(client, actors):
    r = client.post("/api/devices", json={"device_id": "XRF-LAB1-01", "name": "Olympus Vanta", "laboratory": "Lab 1"},
                    headers=actors[Role.ADMIN][1])
    assert r.status_code == 201
    return r.json()


def dev_headers(device, key=None):
    return {"X-Device-Id": device["device_id"], "X-Device-Key": key or device["device_key"]}


@fr("FR-5.1")
def test_admin_registers_device_with_own_credentials(client, actors, device, db):
    assert device["device_key"] and len(device["device_key"]) >= 24
    stored = db.query(Device).filter_by(device_id="XRF-LAB1-01").one()
    assert stored.secret_hash != device["device_key"]  # only the hash is stored
    listed = client.get("/api/devices", headers=actors[Role.ADMIN][1]).json()
    assert "device_key" not in listed[0]


@fr("FR-5.1")
def test_each_device_gets_a_different_key(client, actors, device):
    other = client.post("/api/devices", json={"device_id": "XRF-LAB1-02", "name": "Second"},
                        headers=actors[Role.ADMIN][1]).json()
    assert other["device_key"] != device["device_key"]


@fr("FR-5.1")
def test_duplicate_or_invalid_device_id_rejected(client, actors, device):
    h = actors[Role.ADMIN][1]
    assert client.post("/api/devices", json={"device_id": "XRF-LAB1-01", "name": "Dup"}, headers=h).status_code == 409
    assert client.post("/api/devices", json={"device_id": "bad id!", "name": "X"}, headers=h).status_code == 422


@fr("FR-5.1")
def test_only_admin_registers_devices(client, actors):
    r = client.post("/api/devices", json={"device_id": "XRF-9", "name": "X"}, headers=actors[Role.MANAGER][1])
    assert r.status_code == 403


@fr("FR-5.2")
def test_device_sends_json(client, flow, device):
    s = flow.register()
    r = client.post("/api/iot/ingest", json={"sample_code": s["sample_code"], "measurements": CASSITERITE},
                    headers=dev_headers(device))
    assert r.status_code == 201 and r.json()["source"] == "Device" and r.json()["sample_id"] == s["id"]


@fr("FR-5.2")
def test_device_uploads_exported_file(client, flow, device):
    s = flow.register()
    r = client.post("/api/iot/ingest-file", data={"sample_code": s["sample_code"]},
                    files={"file": ("export.csv", b"element,concentration,unit\nSn,70,%\n", "text/csv")},
                    headers=dev_headers(device))
    assert r.status_code == 201 and r.json()["file_name"] == "export.csv"


@fr("FR-5.2")
def test_mqtt_message_is_saved(client, flow, device, db):
    s = flow.register()
    payload = json.dumps({"device_key": device["device_key"], "sample_code": s["sample_code"],
                          "measurements": CASSITERITE}).encode()
    result = handle_mqtt_message(db, f"oreconnect/devices/{device['device_id']}/results", payload)
    assert result["ok"] is True
    assert db.get(Device, device["id"]).last_seen_at is not None


@fr("FR-5.2")
def test_device_data_still_validated(client, flow, device):
    s = flow.register()
    r = client.post("/api/iot/ingest", json={"sample_code": s["sample_code"],
                                             "measurements": [{"element": "Qq", "concentration": -1, "unit": "%"}]},
                    headers=dev_headers(device))
    assert r.status_code == 422


@fr("FR-5.3")
@pytest.mark.parametrize("headers", [
    {},
    {"X-Device-Id": "UNKNOWN-1", "X-Device-Key": "anything"},
])
def test_unregistered_device_rejected(client, flow, headers):
    s = flow.register()
    r = client.post("/api/iot/ingest", json={"sample_code": s["sample_code"], "measurements": CASSITERITE},
                    headers=headers)
    assert r.status_code == 401


@fr("FR-5.3")
def test_wrong_key_or_deactivated_device_rejected(client, actors, flow, device):
    s = flow.register()
    body = {"sample_code": s["sample_code"], "measurements": CASSITERITE}
    assert client.post("/api/iot/ingest", json=body, headers=dev_headers(device, "wrong-key")).status_code == 401
    client.patch(f"/api/devices/{device['id']}", json={"active": False}, headers=actors[Role.ADMIN][1])
    assert client.post("/api/iot/ingest", json=body, headers=dev_headers(device)).status_code == 401
    assert client.get(f"/api/samples/{s['id']}/xrf", headers=actors[Role.MANAGER][1]).json() == []


@fr("FR-5.3")
def test_unregistered_device_file_upload_rejected(client, flow):
    s = flow.register()
    r = client.post("/api/iot/ingest-file", data={"sample_code": s["sample_code"]},
                    files={"file": ("export.csv", b"element,concentration,unit\nSn,70,%\n", "text/csv")},
                    headers={"X-Device-Id": "ROGUE", "X-Device-Key": "x"})
    assert r.status_code == 401


@fr("FR-5.3")
def test_mqtt_from_unregistered_device_rejected(flow, db):
    s = flow.register()
    payload = json.dumps({"device_key": "x", "sample_code": s["sample_code"], "measurements": CASSITERITE}).encode()
    result = handle_mqtt_message(db, "oreconnect/devices/ROGUE/results", payload)
    assert result["ok"] is False and "not registered" in result["error"]


@fr("FR-5.3")
def test_mqtt_rejects_garbage_payload(db):
    assert handle_mqtt_message(db, "oreconnect/devices/X/results", b"\xff\xfe not json")["ok"] is False
