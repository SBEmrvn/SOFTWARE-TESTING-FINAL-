"""Report numbers, QR codes and PDF generation (FR-6.3)."""
from __future__ import annotations

import io
import secrets
from datetime import datetime, timezone

import qrcode
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import AnalysisReport

DISCLAIMER = (
    "This report presents XRF composition data recorded by the issuing laboratory. OreConnect does not "
    "replace certified laboratory testing and does not guarantee mineral purity. The mineral classification "
    "was suggested by AI (AI-assisted) and confirmed or overridden by a qualified Lab Manager."
)
_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O/1/I to avoid misreading


def new_report_number(db: Session) -> str:
    """Unique, non-sequential number so valid reports cannot be enumerated on the public page."""
    year = datetime.now(timezone.utc).year
    for _ in range(10):
        number = f"OCR-{year}-" + "".join(secrets.choice(_ALPHABET) for _ in range(8))
        if db.scalar(select(AnalysisReport.id).where(AnalysisReport.report_number == number)) is None:
            return number
    raise RuntimeError("Could not generate a unique report number")


def verification_url(report_number: str) -> str:
    return f"{get_settings().public_base_url.rstrip('/')}/verify/{report_number}"


def qr_png(data: str) -> bytes:
    img = qrcode.make(data, box_size=8, border=2)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def render_pdf(report: AnalysisReport) -> bytes:
    if not report.report_number:
        raise ValueError("Only approved reports have a PDF")
    s = report.sample
    ai = report.ai_analysis
    styles = getSampleStyleSheet()
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm,
                            bottomMargin=16 * mm, title=f"OreConnect report {report.report_number}")
    url = verification_url(report.report_number)
    qr = Image(io.BytesIO(qr_png(url)), width=34 * mm, height=34 * mm)

    head = Table(
        [[Paragraph("<b>OreConnect</b><br/>Mineral Analysis Report", styles["Title"]), qr]],
        colWidths=[130 * mm, 40 * mm],
    )
    head.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))

    def kv(rows):
        t = Table(rows, colWidths=[55 * mm, 115 * mm])
        t.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
            ("BACKGROUND", (0, 0), (0, -1), colors.whitesmoke),
        ]))
        return t

    approved = report.reviewed_at.strftime("%Y-%m-%d %H:%M UTC") if report.reviewed_at else "-"
    status = "REVOKED" if report.revoked else "VALID"
    info = kv([
        ["Report number", report.report_number],
        ["Status at issue", status],
        ["Sample ID", s.sample_code],
        ["Client", s.client_name],
        ["Source location", s.source_location],
        ["Sample type", s.sample_type],
        ["Weight (kg)", f"{s.weight_kg:g}"],
        ["Date received", s.date_received.isoformat()],
        ["Approved by", report.reviewed_by.full_name if report.reviewed_by else "-"],
        ["Approved on", approved],
        ["Mineral (final)", report.final_mineral or "-"],
    ])
    comp_rows = [["Element", "Concentration", "Unit"]] + [
        [m.element, f"{m.concentration:g}", m.unit] for m in report.result_set.measurements
    ]
    comp = Table(comp_rows, colWidths=[40 * mm, 60 * mm, 30 * mm])
    comp.setStyle(TableStyle([
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("BACKGROUND", (0, 0), (-1, 0), colors.lightgrey),
    ]))
    decision = ai.decision.value if ai else "-"
    ai_rows = kv([
        ["Label", ai.label if ai else "AI-assisted"],
        ["Suggested mineral", ai.suggested_mineral if ai else "-"],
        ["Confidence", f"{ai.confidence:.1f}%" if ai else "-"],
        ["Manager decision", decision],
        ["Flags", "; ".join(a["message"] for a in (ai.anomalies or [])) or "None" if ai else "-"],
    ])
    story = [
        head, Spacer(1, 6 * mm),
        Paragraph("<b>Sample and approval</b>", styles["Heading3"]), info, Spacer(1, 4 * mm),
        Paragraph("<b>XRF composition</b>", styles["Heading3"]), comp, Spacer(1, 4 * mm),
        Paragraph("<b>AI-assisted classification</b>", styles["Heading3"]), ai_rows, Spacer(1, 6 * mm),
        Paragraph(f"Verify this report: <font color='blue'>{url}</font>", styles["Normal"]),
        Spacer(1, 3 * mm),
        Paragraph(f"<i>{DISCLAIMER}</i>", styles["Normal"]),
    ]
    doc.build(story)
    return buf.getvalue()
