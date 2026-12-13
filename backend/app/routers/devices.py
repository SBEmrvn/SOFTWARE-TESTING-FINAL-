"""FR-5 IoT equipment: registration (admin) and data ingestion (devices)."""
import secrets

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..iot.gateway import DeviceRejected, authenticate_device, ingest
from ..models import Device, Role, User
from ..schemas import DeviceCreated, DeviceIn, DeviceIngestIn, DeviceOut, DeviceUpdate, ResultSetOut
from ..security import hash_password, require_roles
from ..services.xrf import XRFValidationError, parse_file

router = APIRouter(prefix="/api", tags=["IoT equipment (FR-5)"])
admin_only = require_roles(Role.ADMIN)


@router.post("/devices", response_model=DeviceCreated, status_code=201)
def register_device(body: DeviceIn, db: Session = Depends(get_db), _: User = Depends(admin_only)):
    """FR-5.1: each instrument gets its own key. The key is returned once and stored only as a hash."""
    if db.scalar(select(Device.id).where(Device.device_id == body.device_id)):
        raise HTTPException(409, "A device with this ID is already registered")
    key = secrets.token_urlsafe(24)
    device = Device(**body.model_dump(), secret_hash=hash_password(key), active=True)
    db.add(device)
    db.commit()
    return DeviceCreated(**DeviceOut.model_validate(device).model_dump(), device_key=key)


@router.get("/devices", response_model=list[DeviceOut])
def list_devices(db: Session = Depends(get_db), _: User = Depends(admin_only)):
    return db.scalars(select(Device).order_by(Device.name)).all()


@router.patch("/devices/{device_pk}", response_model=DeviceOut)
def update_device(device_pk: int, body: DeviceUpdate, db: Session = Depends(get_db), _: User = Depends(admin_only)):
    device = db.get(Device, device_pk)
    if device is None:
        raise HTTPException(404, "Device not found")
    device.active = body.active
    db.commit()
    return device


@router.post("/devices/{device_pk}/rotate-key", response_model=DeviceCreated)
def rotate_key(device_pk: int, db: Session = Depends(get_db), _: User = Depends(admin_only)):
    device = db.get(Device, device_pk)
    if device is None:
        raise HTTPException(404, "Device not found")
    key = secrets.token_urlsafe(24)
    device.secret_hash = hash_password(key)
    db.commit()
    return DeviceCreated(**DeviceOut.model_validate(device).model_dump(), device_key=key)


def _fail(e: Exception) -> HTTPException:
    if isinstance(e, DeviceRejected):
        return HTTPException(401, str(e))  # FR-5.3
    return HTTPException(422, {"message": "XRF data is not valid", "errors": e.errors})


@router.post("/iot/ingest", response_model=ResultSetOut, status_code=201)
def device_ingest_json(body: DeviceIngestIn, db: Session = Depends(get_db),
                       x_device_id: str | None = Header(None), x_device_key: str | None = Header(None)):
    """FR-5.2: an instrument (or its lab PC) posts results as JSON with its own credentials."""
    try:
        return ingest(db, x_device_id, x_device_key, body.sample_code, [m.model_dump() for m in body.measurements])
    except (DeviceRejected, XRFValidationError) as e:
        db.rollback()
        raise _fail(e)


@router.post("/iot/ingest-file", response_model=ResultSetOut, status_code=201)
async def device_ingest_file(sample_code: str = Form(...), file: UploadFile = File(...),
                             db: Session = Depends(get_db),
                             x_device_id: str | None = Header(None), x_device_key: str | None = Header(None)):
    """FR-5.2: an instrument uploads its exported CSV/Excel file."""
    try:
        authenticate_device(db, x_device_id, x_device_key)  # reject before reading the file (FR-5.3)
        rows = parse_file(file.filename, await file.read())
        return ingest(db, x_device_id, x_device_key, sample_code, rows, file_name=file.filename)
    except (DeviceRejected, XRFValidationError) as e:
        db.rollback()
        raise _fail(e)
