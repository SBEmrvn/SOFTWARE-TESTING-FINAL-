"""Database models. Each table notes the requirements it serves."""
from __future__ import annotations

import enum
from datetime import date, datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _enum(cls):
    # Store enum values as plain strings so the schema is portable.
    return Enum(cls, native_enum=False, length=32, values_callable=lambda e: [m.value for m in e])


class Role(str, enum.Enum):  # FR-1.2
    ADMIN = "Administrator"
    TECHNICIAN = "Lab Technician"
    MANAGER = "Lab Manager"
    COMPANY = "Mining Company"
    BUYER = "Buyer"


class AccountStatus(str, enum.Enum):  # FR-1.4
    PENDING = "Pending"
    ACTIVE = "Active"
    SUSPENDED = "Suspended"


class SampleStatus(str, enum.Enum):  # FR-2.3
    RECEIVED = "Received"
    ANALYSED = "Analysed"
    UNDER_REVIEW = "Under Review"
    APPROVED = "Approved"
    REJECTED = "Rejected"


class ResultSource(str, enum.Enum):
    MANUAL = "Manual"  # FR-3.1
    FILE = "File import"  # FR-3.2
    DEVICE = "Device"  # FR-5.2


class ReportStatus(str, enum.Enum):  # FR-6.1
    SUBMITTED = "Submitted"
    APPROVED = "Approved"
    REJECTED = "Rejected"


class AIDecision(str, enum.Enum):  # FR-4.5
    PENDING = "Pending"
    ACCEPTED = "Accepted"
    OVERRIDDEN = "Overridden"


class ListingStatus(str, enum.Enum):  # FR-7.2
    DRAFT = "Draft"
    PUBLISHED = "Published"
    WITHDRAWN = "Withdrawn"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(150))
    organization: Mapped[str | None] = mapped_column(String(150))
    phone: Mapped[str | None] = mapped_column(String(40))
    role: Mapped[Role] = mapped_column(_enum(Role))
    status: Mapped[AccountStatus] = mapped_column(_enum(AccountStatus), default=AccountStatus.PENDING)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Sample(Base):
    __tablename__ = "samples"

    id: Mapped[int] = mapped_column(primary_key=True)
    # FR-2.2: set right after insert from the primary key, so it is always unique.
    sample_code: Mapped[str | None] = mapped_column(String(32), unique=True, index=True)
    client_name: Mapped[str] = mapped_column(String(150))
    client_company_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    source_location: Mapped[str] = mapped_column(String(200))
    date_received: Mapped[date] = mapped_column(Date)
    weight_kg: Mapped[float] = mapped_column(Float)
    sample_type: Mapped[str] = mapped_column(String(80))
    notes: Mapped[str | None] = mapped_column(Text)
    status: Mapped[SampleStatus] = mapped_column(_enum(SampleStatus), default=SampleStatus.RECEIVED, index=True)
    registered_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    client_company: Mapped[User | None] = relationship(foreign_keys=[client_company_id])
    registered_by: Mapped[User] = relationship(foreign_keys=[registered_by_id])
    result_sets: Mapped[list[XRFResultSet]] = relationship(
        back_populates="sample", order_by="XRFResultSet.id", cascade="all, delete-orphan"
    )


class XRFResultSet(Base):
    __tablename__ = "xrf_result_sets"

    id: Mapped[int] = mapped_column(primary_key=True)
    # FR-3.3: exactly one sample, never null.
    sample_id: Mapped[int] = mapped_column(ForeignKey("samples.id"), nullable=False, index=True)
    source: Mapped[ResultSource] = mapped_column(_enum(ResultSource))
    device_id: Mapped[int | None] = mapped_column(ForeignKey("devices.id"))
    file_name: Mapped[str | None] = mapped_column(String(255))
    entered_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    sample: Mapped[Sample] = relationship(back_populates="result_sets")
    measurements: Mapped[list[XRFMeasurement]] = relationship(
        back_populates="result_set", cascade="all, delete-orphan", order_by="XRFMeasurement.id"
    )


class XRFMeasurement(Base):
    __tablename__ = "xrf_measurements"

    id: Mapped[int] = mapped_column(primary_key=True)
    result_set_id: Mapped[int] = mapped_column(ForeignKey("xrf_result_sets.id"), index=True)
    element: Mapped[str] = mapped_column(String(3))
    concentration: Mapped[float] = mapped_column(Float)
    unit: Mapped[str] = mapped_column(String(8))

    result_set: Mapped[XRFResultSet] = relationship(back_populates="measurements")


class AIAnalysis(Base):  # FR-4
    __tablename__ = "ai_analyses"

    id: Mapped[int] = mapped_column(primary_key=True)
    sample_id: Mapped[int] = mapped_column(ForeignKey("samples.id"), index=True)
    result_set_id: Mapped[int] = mapped_column(ForeignKey("xrf_result_sets.id"))
    suggested_mineral: Mapped[str] = mapped_column(String(80))
    confidence: Mapped[float] = mapped_column(Float)  # 0-100, FR-4.2
    probabilities: Mapped[dict] = mapped_column(JSON, default=dict)
    anomalies: Mapped[list] = mapped_column(JSON, default=list)  # FR-4.3
    label: Mapped[str] = mapped_column(String(20), default="AI-assisted")  # FR-4.4
    model_version: Mapped[str] = mapped_column(String(40))
    decision: Mapped[AIDecision] = mapped_column(_enum(AIDecision), default=AIDecision.PENDING)
    final_mineral: Mapped[str | None] = mapped_column(String(80))
    decided_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AnalysisReport(Base):  # FR-6
    __tablename__ = "analysis_reports"

    id: Mapped[int] = mapped_column(primary_key=True)
    sample_id: Mapped[int] = mapped_column(ForeignKey("samples.id"), index=True)
    result_set_id: Mapped[int] = mapped_column(ForeignKey("xrf_result_sets.id"))
    ai_analysis_id: Mapped[int] = mapped_column(ForeignKey("ai_analyses.id"))
    status: Mapped[ReportStatus] = mapped_column(_enum(ReportStatus), default=ReportStatus.SUBMITTED, index=True)
    technician_notes: Mapped[str | None] = mapped_column(Text)
    submitted_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    reviewed_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    review_comment: Mapped[str | None] = mapped_column(Text)  # required on rejection, FR-6.2
    final_mineral: Mapped[str | None] = mapped_column(String(80))
    report_number: Mapped[str | None] = mapped_column(String(32), unique=True, index=True)  # FR-6.3
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)
    revoked_reason: Mapped[str | None] = mapped_column(Text)

    sample: Mapped[Sample] = relationship()
    result_set: Mapped[XRFResultSet] = relationship()
    ai_analysis: Mapped[AIAnalysis] = relationship()
    submitted_by: Mapped[User] = relationship(foreign_keys=[submitted_by_id])
    reviewed_by: Mapped[User | None] = relationship(foreign_keys=[reviewed_by_id])


class Device(Base):  # FR-5.1
    __tablename__ = "devices"

    id: Mapped[int] = mapped_column(primary_key=True)
    device_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    model: Mapped[str | None] = mapped_column(String(120))
    laboratory: Mapped[str | None] = mapped_column(String(150))
    secret_hash: Mapped[str] = mapped_column(String(255))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Listing(Base):  # FR-7
    __tablename__ = "listings"

    id: Mapped[int] = mapped_column(primary_key=True)
    company_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    report_id: Mapped[int | None] = mapped_column(ForeignKey("analysis_reports.id"))
    mineral_type: Mapped[str] = mapped_column(String(80), index=True)
    quantity_tonnes: Mapped[float] = mapped_column(Float)
    grade_percent: Mapped[float] = mapped_column(Float)
    location: Mapped[str] = mapped_column(String(200))
    price_usd_per_tonne: Mapped[float] = mapped_column(Float)
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[ListingStatus] = mapped_column(_enum(ListingStatus), default=ListingStatus.DRAFT, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    company: Mapped[User] = relationship()
    report: Mapped[AnalysisReport | None] = relationship()


class Enquiry(Base):  # FR-7.5
    __tablename__ = "enquiries"

    id: Mapped[int] = mapped_column(primary_key=True)
    listing_id: Mapped[int] = mapped_column(ForeignKey("listings.id"), index=True)
    buyer_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    message: Mapped[str] = mapped_column(Text)
    quantity_tonnes: Mapped[float | None] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    listing: Mapped[Listing] = relationship()
    buyer: Mapped[User] = relationship()
