"""Unit and white-box tests UT-01 .. UT-14 (testing plan section 6).

Units are tested in isolation: services.xrf, ai.classifier, services.reports, security.
"""
import io
import re
from datetime import date, datetime, timedelta, timezone

import jwt
import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from openpyxl import Workbook

from app.ai.classifier import AI_LABEL, get_classifier
from app.config import get_settings
from app.database import get_db
from app.models import (AIAnalysis, AIDecision, AccountStatus, AnalysisReport, ReportStatus, ResultSource, Role, Sample,
                        SampleStatus, User, XRFMeasurement, XRFResultSet)
from app.security import create_access_token, hash_password, require_roles, verify_password
from app.services import reports as report_svc
from app.services.xrf import MAX_ROWS, Measurement, XRFValidationError, parse_file, validate_rows
from conftest import TestSession


def m(**pct):
    return [Measurement(el, v, "%") for el, v in pct.items()]


# ---------------------------------------------------------------- services.xrf.validate_rows
def test_UT_01_valid_rows_accepted(record_property):
    ms = validate_rows([{"element": "Sn", "concentration": 71.5, "unit": "%"},
                        {"element": "Fe", "concentration": 2.1, "unit": "%"},
                        {"element": "Ta", "concentration": 3000, "unit": "ppm"}])
    record_property("actual", f"{len(ms)} measurements returned: " + ", ".join(f"{x.element} {x.concentration} {x.unit}" for x in ms))
    assert len(ms) == 3 and ms[2].percent == 0.3


def test_UT_02_unknown_element_rejected(record_property):
    with pytest.raises(XRFValidationError) as e:
        validate_rows([{"element": "Xq", "concentration": 1, "unit": "%"}])
    record_property("actual", "; ".join(e.value.errors))
    assert "not a known element" in str(e.value)


@pytest.mark.parametrize("value,expected", [(-1, "must not be negative"), ("abc", "not a number"),
                                            ("NaN", "not a number"), (100.01, "above 100%")])
def test_UT_03_invalid_concentrations_rejected(record_property, value, expected):
    with pytest.raises(XRFValidationError) as e:
        validate_rows([{"element": "Sn", "concentration": value, "unit": "%"}])
    record_property("actual", f"{value!r}: " + "; ".join(e.value.errors))
    assert expected in str(e.value)


def test_UT_04_boundaries_accepted(record_property):
    ms = validate_rows([{"element": "Au", "concentration": 0, "unit": "ppm"},
                        {"element": "Fe", "concentration": 100, "unit": "%"}])
    record_property("actual", f"0 ppm and 100 % accepted ({len(ms)} rows)")
    assert len(ms) == 2


def test_UT_05_empty_duplicate_missing(record_property):
    errors = []
    for rows, expected in (([], "No XRF results"),
                           ([{"element": "Fe", "concentration": 1, "unit": "%"}, {"element": "fe", "concentration": 2, "unit": "%"}], "more than once"),
                           ([{"element": "Sn", "concentration": 1, "unit": ""}], "missing unit")):
        with pytest.raises(XRFValidationError) as e:
            validate_rows(rows)
        errors.append(str(e.value))
        assert expected in str(e.value)
    record_property("actual", " | ".join(errors))


def test_UT_05b_row_limit_boundary(record_property):
    """BVA on the row limit: MAX_ROWS + 1 rows are rejected before any row is checked."""
    over = [{"element": "Sn", "concentration": 1, "unit": "%"}] * (MAX_ROWS + 1)
    with pytest.raises(XRFValidationError) as e:
        validate_rows(over)
    record_property("actual", f"{MAX_ROWS + 1} rows: {e.value.errors[0]}")
    assert "Too many rows" in str(e.value)


# ---------------------------------------------------------------- services.xrf.parse_file
def test_UT_06_parse_valid_csv_and_xlsx(record_property):
    csv_rows = parse_file("r.csv", b"Element,Concentration,Unit\nSn,70.2,%\nFe,1.1,%\n")
    wb = Workbook(); ws = wb.active
    ws.append(["element", "concentration", "unit"]); ws.append(["W", 55.0, "%"]); ws.append(["Mn", 8, "%"])
    buf = io.BytesIO(); wb.save(buf)
    xlsx_rows = parse_file("r.xlsx", buf.getvalue())
    record_property("actual", f"CSV rows {csv_rows}; XLSX rows {xlsx_rows}")
    assert csv_rows[0] == {"element": "Sn", "concentration": "70.2", "unit": "%"}
    assert xlsx_rows[0]["element"] == "W" and len(xlsx_rows) == 2


@pytest.mark.parametrize("name,content,expected", [
    ("data.txt", b"element,concentration,unit\nSn,1,%", "Only .csv and .xlsx"),
    ("data.csv", b"", "empty"),
    ("data.csv", b"el,conc\nSn,1", "Header row"),
    ("data.xlsx", b"not excel", "Could not read"),
    ("big.csv", b"x" * (2 * 1024 * 1024 + 1), "larger than 2 MB"),
], ids=["txt", "empty-csv", "wrong-header", "corrupt-xlsx", "over-2MB"])
def test_UT_07_parse_bad_files(record_property, name, content, expected):
    with pytest.raises(XRFValidationError) as e:
        parse_file(name, content)
    record_property("actual", f"{name}: {e.value.errors[0]}")
    assert expected in str(e.value)


# ---------------------------------------------------------------- ai.classifier
@pytest.mark.parametrize("composition,expected", [
    (dict(Sn=70, Fe=2, Si=4), "Cassiterite (tin ore)"),
    (dict(Ta=30, Nb=22, Fe=8, Mn=6), "Coltan (columbite-tantalite)"),
    (dict(W=52, Fe=10, Mn=7), "Wolframite (tungsten ore)"),
    (dict(Fe=62, Si=4, Al=1.5), "Hematite (iron ore)"),
    (dict(Li=3.1, Al=13.5, Si=29), "Spodumene (lithium ore)"),
    (dict(Be=4.2, Al=8.5, Si=30), "Beryl"),
    (dict(Si=40, Au=0.003, Fe=2, S=1), "Gold-bearing quartz"),
])
def test_UT_08_classifier_reference_minerals(record_property, composition, expected):
    p = get_classifier().predict(m(**composition))
    record_property("actual", f"{p.suggested_mineral} ({p.confidence}%)")
    assert p.suggested_mineral == expected


def test_UT_09_confidence_range_and_label(record_property):
    p = get_classifier().predict(m(Sn=70, Fe=2, Si=4))
    record_property("actual", f"confidence {p.confidence}, label '{p.label}', probabilities sum {sum(p.probabilities.values()):.1f}")
    assert 0 <= p.confidence <= 100 and p.label == AI_LABEL == "AI-assisted"


@pytest.mark.parametrize("composition,flag", [
    (dict(Sn=65, Fe=2, Si=4, U=0.2), "RADIOACTIVE"),
    (dict(Sn=65, Fe=2, Si=4, As=1.5), "TOXIC_ELEMENT"),
    (dict(Sn=78, Fe=20, Si=10), "SUM_OVER_100"),
    (dict(Cu=30, Zn=25, Pb=1.5), "UNUSUAL_PATTERN"),
])
def test_UT_10_anomaly_flags(record_property, composition, flag):
    codes = [a["code"] for a in get_classifier().predict(m(**composition)).anomalies]
    record_property("actual", f"flags: {codes}")
    assert flag in codes


def test_UT_10b_typical_ore_has_no_flags(record_property):
    codes = [a["code"] for a in get_classifier().predict(m(Sn=70, Fe=2, Si=4)).anomalies]
    record_property("actual", f"flags: {codes or 'none'}")
    assert codes == []


# ---------------------------------------------------------------- services.reports
def test_UT_11_report_numbers_unique(db, record_property):
    numbers = {report_svc.new_report_number(db) for _ in range(50)}
    sample = sorted(numbers)[0]
    record_property("actual", f"{len(numbers)} distinct numbers, e.g. {sample}")
    assert len(numbers) == 50 and all(re.fullmatch(r"OCR-\d{4}-[A-HJ-NP-Z2-9]{8}", n) for n in numbers)


# ---------------------------------------------------------------- security
def test_UT_12_password_hashing(record_property):
    h = hash_password("Correct-Horse-1")
    results = (verify_password("Correct-Horse-1", h), verify_password("wrong", h), verify_password("x", "not-a-bcrypt-hash"))
    record_property("actual", f"correct={results[0]}, wrong={results[1]}, malformed hash={results[2]}; hash starts {h[:4]}")
    assert results == (True, False, False) and h.startswith("$2")


def test_UT_13_require_roles(make_user, record_property):
    app = FastAPI()

    @app.get("/manager-only")
    def manager_only(user: User = Depends(require_roles(Role.MANAGER))):
        return {"ok": user.id}

    def _db():
        s = TestSession()
        try:
            yield s
        finally:
            s.close()
    app.dependency_overrides[get_db] = _db
    c = TestClient(app)

    mgr = make_user(Role.MANAGER)
    buyer = make_user(Role.BUYER)
    suspended = make_user(Role.MANAGER, status=AccountStatus.SUSPENDED)
    expired = jwt.encode({"sub": str(mgr.id), "exp": datetime.now(timezone.utc) - timedelta(minutes=1)},
                         get_settings().secret_key, algorithm="HS256")

    def call(token):
        return c.get("/manager-only", headers={"Authorization": f"Bearer {token}"} if token else {}).status_code

    codes = {"allowed": call(create_access_token(mgr)), "other role": call(create_access_token(buyer)),
             "suspended": call(create_access_token(suspended)), "bad token": call("garbage"),
             "expired token": call(expired), "no token": call(None)}
    record_property("actual", ", ".join(f"{k}={v}" for k, v in codes.items()))
    assert codes == {"allowed": 200, "other role": 403, "suspended": 401, "bad token": 401, "expired token": 401, "no token": 401}


def _transient_report(number):
    s = Sample(sample_code="OC-2026-000001", client_name="Kivu", source_location="Rutsiro", date_received=date(2026, 10, 1),
               weight_kg=2.5, sample_type="Ore concentrate", status=SampleStatus.APPROVED)
    rs = XRFResultSet(source=ResultSource.MANUAL)
    rs.measurements = [XRFMeasurement(element="Sn", concentration=71.5, unit="%")]
    ai = AIAnalysis(suggested_mineral="Cassiterite (tin ore)", confidence=85.0, anomalies=[], label="AI-assisted",
                    model_version="t", decision=AIDecision.ACCEPTED)
    reviewer = User(full_name="Jean Habimana", organization="Kigali Minerals Lab", email="m@example.com", password_hash="x",
                    role=Role.MANAGER)
    return AnalysisReport(report_number=number, status=ReportStatus.APPROVED, final_mineral="Cassiterite (tin ore)",
                          reviewed_at=datetime(2026, 12, 1, tzinfo=timezone.utc), sample=s, result_set=rs, ai_analysis=ai,
                          reviewed_by=reviewer)


def test_UT_14_render_pdf(record_property):
    pdf = report_svc.render_pdf(_transient_report("OCR-2026-ABCDEFGH"))
    with pytest.raises(ValueError):
        report_svc.render_pdf(_transient_report(None))
    record_property("actual", f"approved: {len(pdf)} bytes starting {pdf[:5]!r}; no number: ValueError raised")
    assert pdf.startswith(b"%PDF")
