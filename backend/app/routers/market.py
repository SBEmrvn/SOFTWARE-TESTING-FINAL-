"""FR-7 Mineral marketplace."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import AnalysisReport, Enquiry, Listing, ListingStatus, ReportStatus, Role, Sample, User
from ..schemas import EnquiryIn, EnquiryOut, ListingIn, ListingOut
from ..security import require_roles

router = APIRouter(prefix="/api", tags=["Marketplace (FR-7)"])
company = require_roles(Role.COMPANY)
buyer = require_roles(Role.BUYER)


def _out(listing: Listing) -> ListingOut:
    o = ListingOut.model_validate(listing)
    o.company_name = listing.company.organization or listing.company.full_name
    o.report_number = listing.report.report_number if listing.report else None
    return o


def _check_report(db: Session, user: User, report_id: int) -> AnalysisReport:
    """FR-7.2: the report must be approved, not revoked, and belong to this company's sample."""
    r = db.get(AnalysisReport, report_id)
    if r is None or r.sample.client_company_id != user.id:
        raise HTTPException(422, "Report not found among your approved reports")
    if r.status != ReportStatus.APPROVED or r.revoked:
        raise HTTPException(422, "A listing can only be linked to an approved, valid analysis report")
    return r


def _own_listing(db: Session, user: User, listing_id: int) -> Listing:
    listing = db.get(Listing, listing_id)
    if listing is None or listing.company_id != user.id:
        raise HTTPException(404, "Listing not found")
    return listing


@router.post("/listings", response_model=ListingOut, status_code=201)
def create_listing(body: ListingIn, db: Session = Depends(get_db), user: User = Depends(company)):
    """FR-7.1: created as a draft; publishing is a separate step guarded by FR-7.2."""
    if body.report_id is not None:
        _check_report(db, user, body.report_id)
    listing = Listing(**body.model_dump(), company_id=user.id, status=ListingStatus.DRAFT)
    db.add(listing)
    db.commit()
    return _out(listing)


@router.put("/listings/{listing_id}", response_model=ListingOut)
def update_listing(listing_id: int, body: ListingIn, db: Session = Depends(get_db), user: User = Depends(company)):
    listing = _own_listing(db, user, listing_id)
    if body.report_id is not None:
        _check_report(db, user, body.report_id)
    elif listing.status == ListingStatus.PUBLISHED:
        raise HTTPException(422, "A published listing must stay linked to an approved report")
    for k, v in body.model_dump().items():
        setattr(listing, k, v)
    db.commit()
    return _out(listing)


@router.post("/listings/{listing_id}/publish", response_model=ListingOut)
def publish_listing(listing_id: int, db: Session = Depends(get_db), user: User = Depends(company)):
    listing = _own_listing(db, user, listing_id)
    if listing.report_id is None:
        raise HTTPException(422, "Link an approved analysis report before publishing")
    _check_report(db, user, listing.report_id)
    listing.status = ListingStatus.PUBLISHED
    listing.published_at = datetime.now(timezone.utc)
    db.commit()
    return _out(listing)


@router.post("/listings/{listing_id}/withdraw", response_model=ListingOut)
def withdraw_listing(listing_id: int, db: Session = Depends(get_db), user: User = Depends(company)):
    listing = _own_listing(db, user, listing_id)
    listing.status = ListingStatus.WITHDRAWN
    db.commit()
    return _out(listing)


@router.get("/listings/mine", response_model=list[ListingOut])
def my_listings(db: Session = Depends(get_db), user: User = Depends(company)):
    return [_out(x) for x in db.scalars(select(Listing).where(Listing.company_id == user.id).order_by(Listing.id.desc()))]


def _published_query():
    # Hide listings whose report was revoked after publishing.
    return (select(Listing).join(AnalysisReport, Listing.report_id == AnalysisReport.id)
            .where(Listing.status == ListingStatus.PUBLISHED, AnalysisReport.status == ReportStatus.APPROVED,
                   AnalysisReport.revoked.is_(False)))


@router.get("/listings", response_model=list[ListingOut])
def search_listings(
    mineral_type: str | None = Query(None, max_length=80),
    min_grade: float | None = Query(None, ge=0, le=100),
    max_grade: float | None = Query(None, ge=0, le=100),
    min_quantity: float | None = Query(None, ge=0),
    max_quantity: float | None = Query(None, ge=0),
    location: str | None = Query(None, max_length=200),
    sort: str = Query("newest", pattern="^(newest|price_asc|price_desc|grade_desc)$"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    _: User = Depends(buyer),
):
    """FR-7.3: search and filter published listings."""
    q = _published_query()
    if mineral_type:
        q = q.where(func.lower(Listing.mineral_type).like(f"%{mineral_type.strip().lower()}%"))
    if min_grade is not None:
        q = q.where(Listing.grade_percent >= min_grade)
    if max_grade is not None:
        q = q.where(Listing.grade_percent <= max_grade)
    if min_quantity is not None:
        q = q.where(Listing.quantity_tonnes >= min_quantity)
    if max_quantity is not None:
        q = q.where(Listing.quantity_tonnes <= max_quantity)
    if location:
        q = q.where(func.lower(Listing.location).like(f"%{location.strip().lower()}%"))
    order = {
        "newest": Listing.published_at.desc(),
        "price_asc": Listing.price_usd_per_tonne.asc(),
        "price_desc": Listing.price_usd_per_tonne.desc(),
        "grade_desc": Listing.grade_percent.desc(),
    }[sort]
    return [_out(x) for x in db.scalars(q.order_by(order, Listing.id.desc()).limit(limit).offset(offset))]


@router.get("/listings/{listing_id}", response_model=ListingOut)
def get_listing(listing_id: int, db: Session = Depends(get_db),
                user: User = Depends(require_roles(Role.BUYER, Role.COMPANY))):
    listing = db.get(Listing, listing_id)
    if listing is None:
        raise HTTPException(404, "Listing not found")
    if user.role == Role.COMPANY and listing.company_id != user.id:
        raise HTTPException(404, "Listing not found")
    if user.role == Role.BUYER and db.scalar(_published_query().where(Listing.id == listing_id)) is None:
        raise HTTPException(404, "Listing not found")
    return _out(listing)


@router.post("/listings/{listing_id}/enquiries", response_model=EnquiryOut, status_code=201)
def send_enquiry(listing_id: int, body: EnquiryIn, db: Session = Depends(get_db), user: User = Depends(buyer)):
    """FR-7.5"""
    listing = db.scalar(_published_query().where(Listing.id == listing_id))
    if listing is None:
        raise HTTPException(404, "Listing not found")
    e = Enquiry(listing_id=listing.id, buyer_id=user.id, message=body.message.strip(),
                quantity_tonnes=body.quantity_tonnes)
    db.add(e)
    db.commit()
    return _enq(e)


def _enq(e: Enquiry) -> EnquiryOut:
    o = EnquiryOut.model_validate(e)
    o.buyer_name, o.buyer_email, o.buyer_organization = e.buyer.full_name, e.buyer.email, e.buyer.organization
    o.listing_mineral = e.listing.mineral_type
    return o


@router.get("/enquiries", response_model=list[EnquiryOut])
def list_enquiries(db: Session = Depends(get_db), user: User = Depends(require_roles(Role.COMPANY, Role.BUYER))):
    """Sellers see enquiries on their listings; buyers see the ones they sent."""
    q = select(Enquiry).join(Listing).order_by(Enquiry.id.desc())
    q = q.where(Listing.company_id == user.id) if user.role == Role.COMPANY else q.where(Enquiry.buyer_id == user.id)
    return [_enq(e) for e in db.scalars(q.limit(500))]
