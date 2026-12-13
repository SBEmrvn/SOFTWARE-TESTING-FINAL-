"""IoT equipment integration (FR-5.2, FR-5.3).

One ingestion function is shared by the HTTP endpoint (file export / JSON) and the MQTT
subscriber, so both paths enforce the same device check: unknown, inactive or wrongly
authenticated devices are rejected before anything touches the database.
"""
from __future__ import annotations

import json
import logging
import threading

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Device, ResultSource, Sample, utcnow
from ..security import verify_password
from ..services.xrf import XRFValidationError, save_result_set, validate_rows

log = logging.getLogger("oreconnect.iot")


class DeviceRejected(Exception):
    """FR-5.3: data from an unregistered or unauthenticated device."""


def authenticate_device(db: Session, device_id: str | None, device_key: str | None) -> Device:
    if not device_id or not device_key:
        raise DeviceRejected("Device ID and key are required")
    device = db.scalar(select(Device).where(Device.device_id == device_id))
    if device is None or not device.active or not verify_password(device_key, device.secret_hash):
        log.warning("Rejected data from device %r", device_id)
        raise DeviceRejected("Device is not registered or credentials are invalid")
    return device


def ingest(db: Session, device_id: str | None, device_key: str | None, sample_code: str | None,
           rows: list[dict], file_name: str | None = None):
    device = authenticate_device(db, device_id, device_key)
    sample = db.scalar(select(Sample).where(Sample.sample_code == (sample_code or "").strip()))
    if sample is None:
        raise XRFValidationError([f"Sample '{sample_code}' is not registered"])
    measurements = validate_rows(rows)
    rs = save_result_set(db, sample, measurements, ResultSource.DEVICE, device_id=device.id, file_name=file_name)
    device.last_seen_at = utcnow()
    db.commit()
    return rs


def handle_mqtt_message(db: Session, topic: str, payload: bytes) -> dict:
    """Process one MQTT message. Topic: oreconnect/devices/<device_id>/results.

    Payload JSON: {"device_key": "...", "sample_code": "OC-2026-000001",
                   "measurements": [{"element": "Sn", "concentration": 70.1, "unit": "%"}]}
    """
    parts = topic.split("/")
    topic_device = parts[2] if len(parts) >= 4 else None
    try:
        data = json.loads(payload.decode("utf-8"))
        if not isinstance(data, dict):
            raise ValueError
    except (UnicodeDecodeError, ValueError):
        return {"ok": False, "error": "Payload is not valid JSON"}
    try:
        rs = ingest(db, topic_device, data.get("device_key"), data.get("sample_code"),
                    data.get("measurements") or [])
        return {"ok": True, "result_set_id": rs.id}
    except DeviceRejected as e:
        db.rollback()
        return {"ok": False, "error": str(e)}
    except XRFValidationError as e:
        db.rollback()
        return {"ok": False, "error": str(e)}


class MQTTGateway:
    def __init__(self, session_factory, host: str, port: int, topic: str):
        self.session_factory, self.host, self.port, self.topic = session_factory, host, port, topic
        self.client = None

    def start(self):
        import paho.mqtt.client as mqtt

        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="oreconnect-gateway")
        self.client.on_connect = lambda c, u, f, rc, p=None: c.subscribe(self.topic, qos=1)
        self.client.on_message = self._on_message
        try:
            self.client.connect_async(self.host, self.port)
            self.client.loop_start()
            log.info("MQTT gateway connecting to %s:%s, topic %s", self.host, self.port, self.topic)
        except Exception as e:  # broker missing should not stop the API
            log.error("MQTT gateway could not start: %s", e)

    def _on_message(self, client, userdata, msg):
        db = self.session_factory()
        try:
            result = handle_mqtt_message(db, msg.topic, msg.payload)
            log.info("MQTT %s -> %s", msg.topic, result)
        finally:
            db.close()

    def stop(self):
        if self.client:
            self.client.loop_stop()
            self.client.disconnect()
