"""Samples (FR-2), XRF results (FR-3), AI analysis (FR-4) and report submission/review (FR-6.1-6.3)."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..ai.classifier import get_classifier, known_minerals
from ..database import get_db
from ..models import (
    AIAnalysis,
    AIDecision,
    AnalysisReport,
    ReportStatus,
    ResultSource,
    Role,
    Sample,
    SampleStatus,
    User,
    XRFResultSet,
)
from ..schemas import (
    AIAnalysisOut,
    ManualXRFIn,
    ReportDetail,
    ReportOut,
    ResultSetOut,
    ReviewIn,
    RevokeIn,
    SampleIn,
    SampleOut,
    SubmitReportIn,
)
from ..security import require_roles
from ..services import reports as report_svc
from ..services.xrf import XRFValidationError, parse_file, save_result_set, to_measurements, validate_rows

router = APIRouter(prefix="/api", tags=["Laboratory (FR-2, FR-3, FR-4, FR-6)"])
technician = require_roles(Role.TECHNICIAN)
manager = require_roles(Role.MANAGER)
lab_staff = require_roles(Role.TECHNICIAN, Role.MANAGER)


def _sample_or_404(db: Session, sample_id: int) -> Sample:
    s = db.get(Sample, sample_id)
    if s is None:
        raise HTTPException(404, "Sample not found")
    return s


def _xrf_error(e: XRFValidationError) -> HTTPException:
    return HTTPException(422, {"message": "XRF data is not valid", "errors": e.errors})


# ---------- FR-2 Samples ----------
@router.post("/samples", response_model=SampleOut, status_code=201)
def register_sample(body: SampleIn, db: Session = Depends(get_db), user: User = Depends(technician)):
    if body.client_company_id is not None:
        company = db.get(User, body.client_company_id)
        if company is None or company.role != Role.COMPANY:
            raise HTTPException(422, "client_company_id must refer to a Mining Company account")
    sample = Sample(**body.model_dump(), registered_by_id=user.id, status=SampleStatus.RECEIVED)
    db.add(sample)
    db.flush()
    # FR-2.2: derived from the primary key, so unique even under concurrent registrations.
    sample.sample_code = f"OC-{body.date_received.year}-{sample.id:06d}"
    db.commit()
    return sample


@router.get("/samples", response_model=list[SampleOut])
def list_samples(status: SampleStatus | None = None, search: str | None = Query(None, max_length=100),
                 db: Session = Depends(get_db), _: User = Depends(lab_staff)):
    q = select(Sample).order_by(Sample.id.desc())
    if status:
        q = q.where(Sample.status == status)
    if search:
        like = f"%{search.lower()}%"
        q = q.where(func.lower(Sample.sample_code).like(like) | func.lower(Sample.client_name).like(like))
    return db.scalars(q.limit(500)).all()


@router.get("/samples/{sample_id}", response_model=SampleOut)
def get_sample(sample_id: int, db: Session = Depends(get_db), _: User = Depends(lab_staff)):
    return _sample_or_404(db, sample_id)


# ---------- FR-3 XRF ----------
@router.post("/samples/{sample_id}/xrf", response_model=ResultSetOut, status_code=201)
def enter_xrf(sample_id: int, body: ManualXRFIn, db: Session = Depends(get_db), user: User = Depends(technician)):
    sample = _sample_or_404(db, sample_id)
    try:
        ms = validate_rows([m.model_dump() for m in body.measurements])
        rs = save_result_set(db, sample, ms, ResultSource.MANUAL, entered_by_id=user.id)
    except XRFValidationError as e:
        db.rollback()
        raise _xrf_error(e)
    db.commit()
    return rs


@router.post("/samples/{sample_id}/xrf/import", response_model=ResultSetOut, status_code=201)
async def import_xrf(sample_id: int, file: UploadFile = File(...), db: Session = Depends(get_db),
                     user: User = Depends(technician)):
    sample = _sample_or_404(db, sample_id)
    content = await file.read()
    try:
        ms = validate_rows(parse_file(file.filename, content))
        rs = save_result_set(db, sample, ms, ResultSource.FILE, entered_by_id=user.id, file_name=file.filename)
    except XRFValidationError as e:
        db.rollback()
        raise _xrf_error(e)
    db.commit()
    return rs


@router.get("/samples/{sample_id}/xrf", response_model=list[ResultSetOut])
def list_xrf(sample_id: int, db: Session = Depends(get_db), _: User = Depends(lab_staff)):
    return _sample_or_404(db, sample_id).result_sets


@router.get("/xrf/template.csv")
def xrf_template(_: User = Depends(technician)):
    csv = "element,concentration,unit\nSn,72.4,%\nFe,1.8,%\nSi,3.1,%\nTa,1200,ppm\n"
    return Response(csv, media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=xrf_import_template.csv"})


# ---------- FR-4 AI ----------
@router.post("/samples/{sample_id}/ai-analysis", response_model=AIAnalysisOut, status_code=201)
def run_ai(sample_id: int, db: Session = Depends(get_db), _: User = Depends(technician)):
    sample = _sample_or_404(db, sample_id)
    if not sample.result_sets:
        raise HTTPException(409, "Add XRF results before running AI analysis")
    if sample.status not in (SampleStatus.ANALYSED,):
        raise HTTPException(409, f"AI analysis is not available while the sample is {sample.status.value}")
    rs = sample.result_sets[-1]
    pred = get_classifier().predict(to_measurements(rs))
    ai = AIAnalysis(
        sample_id=sample.id, result_set_id=rs.id, suggested_mineral=pred.suggested_mineral,
        confidence=pred.confidence, probabilities=pred.probabilities, anomalies=pred.anomalies,
        label=pred.label, model_version=pred.model_version, decision=AIDecision.PENDING,
    )
    db.add(ai)
    db.commit()
    return ai


@router.get("/samples/{sample_id}/ai-analysis", response_model=list[AIAnalysisOut])
def list_ai(sample_id: int, db: Session = Depends(get_db), _: User = Depends(lab_staff)):
    _sample_or_404(db, sample_id)
    return db.scalars(select(AIAnalysis).where(AIAnalysis.sample_id == sample_id).order_by(AIAnalysis.id.desc())).all()


@router.get("/minerals", response_model=list[str])
def minerals():
    return known_minerals()


# ---------- FR-6 Reports ----------
@router.post("/samples/{sample_id}/reports", response_model=ReportOut, status_code=201)
def submit_report(sample_id: int, body: SubmitReportIn, db: Session = Depends(get_db),
                  user: User = Depends(technician)):
    sample = _sample_or_404(db, sample_id)
    if sample.status != SampleStatus.ANALYSED:
        raise HTTPException(409, f"Only Analysed samples can be submitted (sample is {sample.status.value})")
    rs = sample.result_sets[-1]
    ai = db.scalar(select(AIAnalysis).where(AIAnalysis.result_set_id == rs.id).order_by(AIAnalysis.id.desc()))
    if ai is None:
        raise HTTPException(409, "Run AI analysis on the latest XRF results before submitting")
    report = AnalysisReport(sample_id=sample.id, result_set_id=rs.id, ai_analysis_id=ai.id,
                            technician_notes=body.technician_notes, submitted_by_id=user.id)
    sample.status = SampleStatus.UNDER_REVIEW
    db.add(report)
    db.commit()
    return report


def _detail(r: AnalysisReport) -> ReportDetail:
    d = ReportDetail.model_validate(r)
    if r.report_number:
        d.verification_url = report_svc.verification_url(r.report_number)
    return d


@router.get("/reports", response_model=list[ReportOut])
def list_reports(status: ReportStatus | None = None, sample_id: int | None = None, db: Session = Depends(get_db),
                 user: User = Depends(require_roles(Role.TECHNICIAN, Role.MANAGER, Role.COMPANY))):
    q = select(AnalysisReport).order_by(AnalysisReport.id.desc())
    if sample_id is not None:
        q = q.where(AnalysisReport.sample_id == sample_id)
    if user.role == Role.COMPANY:
        # Mining companies only see approved reports for their own samples.
        q = q.join(Sample).where(Sample.client_company_id == user.id,
                                 AnalysisReport.status == ReportStatus.APPROVED)
    if status:
        q = q.where(AnalysisReport.status == status)
    return db.scalars(q.limit(500)).all()


def can_view_report(db: Session, user: User, r: AnalysisReport) -> bool:
    if user.role in (Role.TECHNICIAN, Role.MANAGER):
        return True
    if r.status != ReportStatus.APPROVED:
        return False
    if user.role == Role.COMPANY:
        return r.sample.client_company_id == user.id
    if user.role == Role.BUYER:  # FR-7.4: only reports behind a published listing
        from ..models import Listing, ListingStatus

        return db.scalar(select(Listing.id).where(Listing.report_id == r.id,
                                                  Listing.status == ListingStatus.PUBLISHED)) is not None
    return False


def _report_for(db: Session, user: User, report_id: int) -> AnalysisReport:
    r = db.get(AnalysisReport, report_id)
    if r is None or not can_view_report(db, user, r):
        raise HTTPException(404, "Report not found")
    return r


@router.get("/reports/{report_id}", response_model=ReportDetail)
def get_report(report_id: int, db: Session = Depends(get_db),
               user: User = Depends(require_roles(Role.TECHNICIAN, Role.MANAGER, Role.COMPANY, Role.BUYER))):
    return _detail(_report_for(db, user, report_id))


@router.get("/reports/{report_id}/pdf")
def report_pdf(report_id: int, db: Session = Depends(get_db),
               user: User = Depends(require_roles(Role.TECHNICIAN, Role.MANAGER, Role.COMPANY, Role.BUYER))):
    r = _report_for(db, user, report_id)
    if r.status != ReportStatus.APPROVED:
        raise HTTPException(409, "Only approved reports have a PDF")
    return Response(report_svc.render_pdf(r), media_type="application/pdf",
                    headers={"Content-Disposition": f'inline; filename="{r.report_number}.pdf"'})


@router.get("/reports/{report_id}/qr.png")
def report_qr(report_id: int, db: Session = Depends(get_db),
              user: User = Depends(require_roles(Role.TECHNICIAN, Role.MANAGER, Role.COMPANY, Role.BUYER))):
    r = _report_for(db, user, report_id)
    if not r.report_number:
        raise HTTPException(409, "Only approved reports have a QR code")
    return Response(report_svc.qr_png(report_svc.verification_url(r.report_number)), media_type="image/png")


@router.post("/reports/{report_id}/review", response_model=ReportDetail)
def review_report(report_id: int, body: ReviewIn, db: Session = Depends(get_db), user: User = Depends(manager)):
    r = db.get(AnalysisReport, report_id)
    if r is None:
        raise HTTPException(404, "Report not found")
    if r.status != ReportStatus.SUBMITTED:
        raise HTTPException(409, f"Report has already been {r.status.value.lower()}")
    ai = r.ai_analysis
    now = datetime.now(timezone.utc)

    if not body.approve:
        # FR-6.2: comment required; report and sample go back to the technician.
        if not body.comment or not body.comment.strip():
            raise HTTPException(422, "A comment is required when rejecting a report")
        r.status = ReportStatus.REJECTED
        r.review_comment = body.comment.strip()
        r.sample.status = SampleStatus.REJECTED
    else:
        # FR-4.5: the AI suggestion is never applied on its own.
        if body.ai_decision not in (AIDecision.ACCEPTED, AIDecision.OVERRIDDEN):
            raise HTTPException(422, "Accept or override the AI suggestion before approving")
        if body.ai_decision == AIDecision.ACCEPTED:
            final = ai.suggested_mineral
        else:
            final = (body.final_mineral or "").strip()
            if not final:
                raise HTTPException(422, "Give the mineral classification when overriding the AI suggestion")
        ai.decision, ai.final_mineral, ai.decided_by_id = body.ai_decision, final, user.id
        r.status = ReportStatus.APPROVED
        r.final_mineral = final
        r.review_comment = (body.comment or "").strip() or None
        r.report_number = report_svc.new_report_number(db)  # FR-6.3
        r.sample.status = SampleStatus.APPROVED
    r.reviewed_by_id, r.reviewed_at = user.id, now
    db.commit()
    db.refresh(r)
    return _detail(r)


@router.post("/reports/{report_id}/revoke", response_model=ReportOut)
def revoke_report(report_id: int, body: RevokeIn, db: Session = Depends(get_db), _: User = Depends(manager)):
    """Makes the public verification page show Revoked (FR-6.4)."""
    r = db.get(AnalysisReport, report_id)
    if r is None or r.status != ReportStatus.APPROVED:
        raise HTTPException(404, "Approved report not found")
    r.revoked, r.revoked_reason = True, body.reason
    db.commit()
    return r
