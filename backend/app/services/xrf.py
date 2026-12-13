"""XRF validation (FR-3.4), file import parsing (FR-3.2) and saving result sets (FR-3.3)."""
from __future__ import annotations

import csv
import io
import math
from dataclasses import dataclass

from sqlalchemy.orm import Session

from ..models import ResultSource, Sample, SampleStatus, XRFMeasurement, XRFResultSet

# All 118 element symbols. "Known element" in FR-3.4 means a real chemical element.
KNOWN_ELEMENTS = {
    s.lower(): s
    for s in (
        "H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn Ga Ge As Se Br "
        "Kr Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb Te I Xe Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er "
        "Tm Yb Lu Hf Ta W Re Os Ir Pt Au Hg Tl Pb Bi Po At Rn Fr Ra Ac Th Pa U Np Pu Am Cm Bk Cf Es Fm Md "
        "No Lr Rf Db Sg Bh Hs Mt Ds Rg Cn Nh Fl Mc Lv Ts Og"
    ).split()
}
ALLOWED_UNITS = {"%": "%", "wt%": "%", "ppm": "ppm"}
MAX_ROWS = 200
MAX_FILE_BYTES = 2 * 1024 * 1024


class XRFValidationError(ValueError):
    def __init__(self, errors: list[str]):
        super().__init__("; ".join(errors))
        self.errors = errors


@dataclass
class Measurement:
    element: str
    concentration: float
    unit: str

    @property
    def percent(self) -> float:
        return self.concentration / 10_000 if self.unit == "ppm" else self.concentration


def _blank(v) -> bool:
    return v is None or (isinstance(v, str) and v.strip() == "")


def validate_rows(rows: list[dict]) -> list[Measurement]:
    """Validate raw rows. Raises XRFValidationError listing every problem found.

    Rules (FR-3.4): every field present, element is a known element,
    concentration numeric and non-negative, unit is % or ppm, no duplicate element.
    """
    errors: list[str] = []
    out: list[Measurement] = []
    seen: set[str] = set()
    if not rows:
        raise XRFValidationError(["No XRF results were provided"])
    if len(rows) > MAX_ROWS:
        raise XRFValidationError([f"Too many rows (max {MAX_ROWS})"])

    for i, row in enumerate(rows, start=1):
        el_raw, conc_raw, unit_raw = row.get("element"), row.get("concentration"), row.get("unit")
        missing = [n for n, v in (("element", el_raw), ("concentration", conc_raw), ("unit", unit_raw)) if _blank(v)]
        if missing:
            errors.append(f"Row {i}: missing {', '.join(missing)}")
            continue
        element = KNOWN_ELEMENTS.get(str(el_raw).strip().lower())
        if element is None:
            errors.append(f"Row {i}: '{el_raw}' is not a known element")
        try:
            conc = float(str(conc_raw).strip()) if not isinstance(conc_raw, (int, float)) else float(conc_raw)
            if isinstance(conc_raw, bool) or math.isnan(conc) or math.isinf(conc):
                raise ValueError
        except (TypeError, ValueError):
            errors.append(f"Row {i}: concentration '{conc_raw}' is not a number")
            conc = None
        if conc is not None and conc < 0:
            errors.append(f"Row {i}: concentration must not be negative")
        unit = ALLOWED_UNITS.get(str(unit_raw).strip().lower())
        if unit is None:
            errors.append(f"Row {i}: unit '{unit_raw}' must be % or ppm")
        if conc is not None and unit == "%" and conc > 100:
            errors.append(f"Row {i}: concentration above 100%")
        # DEF-02: 1,000,000 ppm = 100 %, so anything above it is as impossible as a percentage above 100.
        if conc is not None and unit == "ppm" and conc > 1_000_000:
            errors.append(f"Row {i}: concentration above 1,000,000 ppm (100%)")
        if element and element in seen:
            errors.append(f"Row {i}: element {element} appears more than once")
        if element:
            seen.add(element)
        if element and conc is not None and conc >= 0 and unit:
            out.append(Measurement(element, conc, unit))

    if errors:
        raise XRFValidationError(errors)
    return out


def _normalise_header(h) -> str:
    return str(h or "").strip().lower()


def parse_file(filename: str, content: bytes) -> list[dict]:
    """FR-3.2: read rows with columns element, concentration, unit from CSV or Excel."""
    if len(content) > MAX_FILE_BYTES:
        raise XRFValidationError(["File is larger than 2 MB"])
    name = (filename or "").lower()
    if name.endswith(".csv"):
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError:
            raise XRFValidationError(["CSV file must be UTF-8 encoded"])
        reader = csv.reader(io.StringIO(text))
        table = [r for r in reader if any(c.strip() for c in r)]
    elif name.endswith(".xlsx"):
        from openpyxl import load_workbook

        try:
            wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        except Exception:
            raise XRFValidationError(["Could not read the Excel file"])
        ws = wb.active
        table = [list(r) for r in ws.iter_rows(values_only=True) if any(c not in (None, "") for c in r)]
        wb.close()
    else:
        raise XRFValidationError(["Only .csv and .xlsx files are supported"])

    if not table:
        raise XRFValidationError(["The file is empty"])
    header = [_normalise_header(h) for h in table[0]]
    required = ["element", "concentration", "unit"]
    if not all(col in header for col in required):
        raise XRFValidationError(["Header row must contain the columns: element, concentration, unit"])
    idx = {col: header.index(col) for col in required}
    rows = []
    for r in table[1:]:
        rows.append({col: (r[i] if i < len(r) else None) for col, i in idx.items()})
    return rows


def save_result_set(
    db: Session,
    sample: Sample,
    measurements: list[Measurement],
    source: ResultSource,
    entered_by_id: int | None = None,
    device_id: int | None = None,
    file_name: str | None = None,
) -> XRFResultSet:
    """FR-3.3: attach a validated result set to exactly one sample, and move it to Analysed (FR-2.3)."""
    if sample.status not in (SampleStatus.RECEIVED, SampleStatus.ANALYSED, SampleStatus.REJECTED):
        raise XRFValidationError([f"Results cannot be added while the sample is {sample.status.value}"])
    rs = XRFResultSet(
        sample=sample, source=source, entered_by_id=entered_by_id, device_id=device_id, file_name=file_name
    )
    rs.measurements = [XRFMeasurement(element=m.element, concentration=m.concentration, unit=m.unit) for m in measurements]
    db.add(rs)
    sample.status = SampleStatus.ANALYSED
    db.flush()
    return rs


def to_measurements(rs: XRFResultSet) -> list[Measurement]:
    return [Measurement(m.element, m.concentration, m.unit) for m in rs.measurements]
