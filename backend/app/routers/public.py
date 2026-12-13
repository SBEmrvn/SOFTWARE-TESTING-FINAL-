"""FR-6.4 public verification (no login) and FR-1.5 admin dashboard."""
import re

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import (
    AccountStatus,
    AnalysisReport,
    Device,
    Listing,
    ListingStatus,
    ReportStatus,
    Role,
    Sample,
    SampleStatus,
    User,
)
from ..schemas import DashboardOut, VerifyOut
from ..security import require_roles

router = APIRouter(prefix="/api", tags=["Verification (FR-6.4) and dashboard (FR-1.5)"])
_NUMBER_RE = re.compile(r"^[A-Z0-9-]{4,32}$")


@router.get("/verify/{report_number}", response_model=VerifyOut)
def verify(report_number: str, db: Session = Depends(get_db)):
    number = report_number.strip().upper()
    if not _NUMBER_RE.match(number):
        return VerifyOut(report_number=report_number[:32], status="Not Found")
    r = db.scalar(select(AnalysisReport).where(AnalysisReport.report_number == number,
                                               AnalysisReport.status == ReportStatus.APPROVED))
    if r is None:
        return VerifyOut(report_number=number, status="Not Found")
    if r.revoked:
        return VerifyOut(report_number=number, status="Revoked", sample_code=r.sample.sample_code)
    reviewer = r.reviewed_by
    return VerifyOut(
        report_number=number, status="Valid", sample_code=r.sample.sample_code, mineral=r.final_mineral,
        sample_type=r.sample.sample_type, source_location=r.sample.source_location, approved_on=r.reviewed_at,
        laboratory=reviewer.organization if reviewer else None,
    )


@router.get("/dashboard", response_model=DashboardOut)
def dashboard(db: Session = Depends(get_db), _: User = Depends(require_roles(Role.ADMIN))):
    counts = dict(db.execute(select(Sample.status, func.count()).group_by(Sample.status)).all())
    return DashboardOut(
        samples_by_status={s.value: int(counts.get(s, 0)) for s in SampleStatus},
        approved_reports=db.scalar(select(func.count()).select_from(AnalysisReport).where(
            AnalysisReport.status == ReportStatus.APPROVED, AnalysisReport.revoked.is_(False))) or 0,
        revoked_reports=db.scalar(select(func.count()).select_from(AnalysisReport).where(
            AnalysisReport.revoked.is_(True))) or 0,
        # DEF-01: count only listings buyers can actually see (published AND backed by a valid, unrevoked report).
        active_listings=db.scalar(select(func.count()).select_from(Listing)
                                  .join(AnalysisReport, Listing.report_id == AnalysisReport.id).where(
            Listing.status == ListingStatus.PUBLISHED, AnalysisReport.status == ReportStatus.APPROVED,
            AnalysisReport.revoked.is_(False))) or 0,
        pending_users=db.scalar(select(func.count()).select_from(User).where(
            User.status == AccountStatus.PENDING)) or 0,
        devices=db.scalars(select(Device).order_by(Device.name)).all(),
    )
