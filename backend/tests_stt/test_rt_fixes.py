"""Tests added for defect retesting (build 2). Run with the full suite in the regression cycle.

The original failing tests (FT-11b, FT-16b, IT-01) are re-run unchanged as the retest; these add boundary
and error-path checks around each defect. RT-08 (DEF-03, deferred) and RT-09 (503 part of DEF-05, not yet
implemented) are expected to FAIL on build 2: they stay in the suite so the open defects remain visible
and so the fixes can be confirmed when they are delivered.
"""
from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError, OperationalError

from app.database import get_db
from app.main import create_app
from app.models import Listing, ListingStatus, Role, XRFMeasurement, XRFResultSet, ResultSource
from app.services.xrf import XRFValidationError, validate_rows


# DEF-02 ------------------------------------------------------------------------------------------
@pytest.mark.parametrize("value,accepted", [(999_999.9, True), (1_000_000, True), (1_000_000.1, False)],
                         ids=["just-below", "at-limit", "just-above"])
def test_RT_07_ppm_upper_boundary(record_property, value, accepted):
    rows = [{"element": "Ta", "concentration": value, "unit": "ppm"}]
    if accepted:
        validate_rows(rows)
        record_property("actual", f"{value} ppm accepted")
    else:
        with pytest.raises(XRFValidationError) as e:
            validate_rows(rows)
        record_property("actual", f"{value} ppm rejected: {e.value.errors[0]}")
        assert "1,000,000 ppm" in str(e.value)


# DEF-03 ------------------------------------------------------------------------------------------
def test_RT_08_database_rejects_negative_concentration_and_bad_listing(db, make_user, flow, record_property):
    s = flow.register()
    rs = XRFResultSet(sample_id=s["id"], source=ResultSource.MANUAL)
    rs.measurements = [XRFMeasurement(element="Sn", concentration=-1, unit="%")]
    xrf_rejected = False
    try:
        db.add(rs); db.commit()
    except IntegrityError:
        db.rollback(); xrf_rejected = True
    company = make_user(Role.COMPANY)
    listing_rejected = False
    try:
        db.add(Listing(company_id=company.id, mineral_type="Tin", quantity_tonnes=5, grade_percent=150, location="X",
                       price_usd_per_tonne=10, status=ListingStatus.DRAFT)); db.commit()
    except IntegrityError:
        db.rollback(); listing_rejected = True
    record_property("actual", f"direct insert of concentration -1 rejected={xrf_rejected}; listing with grade 150 rejected={listing_rejected}")
    assert xrf_rejected and listing_rejected


# DEF-05 ------------------------------------------------------------------------------------------
def test_RT_09_database_outage_returns_503(record_property):
    app = create_app(run_lifespan=False)

    def broken_db():
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))
        yield  # pragma: no cover

    app.dependency_overrides[get_db] = broken_db
    r = TestClient(app, raise_server_exceptions=False).get("/api/verify/OCR-2026-AAAAAAAA")
    record_property("actual", f"HTTP {r.status_code}, Retry-After={r.headers.get('retry-after')}, body {r.json()}")
    assert r.status_code == 503 and "temporarily unavailable" in r.json()["detail"]


def test_RT_10_unresponsive_database_times_out(record_property):
    """A server that accepts TCP connections but never answers: without a timeout the connection waits forever."""
    import socket
    import time
    from app.database import make_engine

    silent = socket.socket()
    silent.bind(("127.0.0.1", 0))
    silent.listen(5)                      # the OS completes the handshake; nobody ever replies
    port = silent.getsockname()[1]
    eng = make_engine(f"postgresql+psycopg://u:p@127.0.0.1:{port}/x")
    t0 = time.perf_counter()
    try:
        with pytest.raises(OperationalError):
            eng.connect()
    finally:
        secs = time.perf_counter() - t0
        silent.close()
        eng.dispose()
    record_property("actual", f"connection to an unresponsive server gave up after {secs:.1f} s with OperationalError")
    assert secs < 10
