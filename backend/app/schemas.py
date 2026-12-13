"""Request and response models."""
from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from .models import (
    AccountStatus,
    AIDecision,
    ListingStatus,
    ReportStatus,
    ResultSource,
    Role,
    SampleStatus,
)


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---- Users (FR-1) ----
class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class SignupIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=150)
    organization: str | None = Field(default=None, max_length=150)
    phone: str | None = Field(default=None, max_length=40)
    requested_role: Role

    @field_validator("requested_role")
    @classmethod
    def no_self_admin(cls, v: Role) -> Role:
        if v == Role.ADMIN:
            raise ValueError("Administrator accounts can only be created by an Administrator")
        return v


class UserOut(ORM):
    id: int
    email: str
    full_name: str
    organization: str | None
    phone: str | None
    role: Role
    status: AccountStatus
    created_at: datetime


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class AdminUserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=150)
    organization: str | None = None
    phone: str | None = None
    role: Role


class UserUpdate(BaseModel):
    role: Role | None = None
    status: AccountStatus | None = None


# ---- Samples (FR-2) ----
class SampleIn(BaseModel):
    client_name: str = Field(min_length=2, max_length=150)
    client_company_id: int | None = None
    source_location: str = Field(min_length=2, max_length=200)
    date_received: date
    weight_kg: float = Field(gt=0, le=100000)
    sample_type: str = Field(min_length=2, max_length=80)
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("date_received")
    @classmethod
    def not_future(cls, v: date) -> date:
        if v > date.today():
            raise ValueError("Date received cannot be in the future")
        return v


class SampleOut(ORM):
    id: int
    sample_code: str | None
    client_name: str
    client_company_id: int | None
    source_location: str
    date_received: date
    weight_kg: float
    sample_type: str
    notes: str | None
    status: SampleStatus
    registered_by_id: int
    created_at: datetime


# ---- XRF (FR-3) ----
class MeasurementIn(BaseModel):
    # Loose types on purpose: validation and error messages come from services.xrf (FR-3.4).
    element: str | None = None
    concentration: float | str | None = None
    unit: str | None = None


class ManualXRFIn(BaseModel):
    measurements: list[MeasurementIn]


class MeasurementOut(ORM):
    element: str
    concentration: float
    unit: str


class ResultSetOut(ORM):
    id: int
    sample_id: int
    source: ResultSource
    file_name: str | None
    device_id: int | None
    created_at: datetime
    measurements: list[MeasurementOut]


# ---- AI (FR-4) ----
class AIAnalysisOut(ORM):
    id: int
    sample_id: int
    result_set_id: int
    suggested_mineral: str
    confidence: float
    probabilities: dict
    anomalies: list
    label: str
    model_version: str
    decision: AIDecision
    final_mineral: str | None
    created_at: datetime


# ---- Reports (FR-6) ----
class SubmitReportIn(BaseModel):
    technician_notes: str | None = Field(default=None, max_length=2000)


class ReviewIn(BaseModel):
    approve: bool
    comment: str | None = Field(default=None, max_length=2000)
    # FR-4.5: manager must explicitly accept or override the AI suggestion when approving.
    ai_decision: AIDecision | None = None
    final_mineral: str | None = Field(default=None, max_length=80)


class RevokeIn(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class ReportOut(ORM):
    id: int
    sample_id: int
    result_set_id: int
    ai_analysis_id: int
    status: ReportStatus
    technician_notes: str | None
    submitted_by_id: int
    submitted_at: datetime
    reviewed_by_id: int | None
    reviewed_at: datetime | None
    review_comment: str | None
    final_mineral: str | None
    report_number: str | None
    revoked: bool
    revoked_reason: str | None


class ReportDetail(ReportOut):
    sample: SampleOut
    result_set: ResultSetOut
    ai_analysis: AIAnalysisOut
    verification_url: str | None = None


class VerifyOut(BaseModel):
    report_number: str
    status: str  # Valid | Revoked | Not Found
    sample_code: str | None = None
    mineral: str | None = None
    sample_type: str | None = None
    source_location: str | None = None
    approved_on: datetime | None = None
    laboratory: str | None = None


# ---- Devices (FR-5) ----
class DeviceIn(BaseModel):
    device_id: str = Field(min_length=3, max_length=64, pattern=r"^[A-Za-z0-9_.-]+$")
    name: str = Field(min_length=2, max_length=120)
    model: str | None = Field(default=None, max_length=120)
    laboratory: str | None = Field(default=None, max_length=150)


class DeviceOut(ORM):
    id: int
    device_id: str
    name: str
    model: str | None
    laboratory: str | None
    active: bool
    last_seen_at: datetime | None
    created_at: datetime


class DeviceCreated(DeviceOut):
    device_key: str  # shown once


class DeviceUpdate(BaseModel):
    active: bool


class DeviceIngestIn(BaseModel):
    sample_code: str
    measurements: list[MeasurementIn]


# ---- Marketplace (FR-7) ----
class ListingIn(BaseModel):
    mineral_type: str = Field(min_length=2, max_length=80)
    quantity_tonnes: float = Field(gt=0, le=1_000_000)
    grade_percent: float = Field(ge=0, le=100)
    location: str = Field(min_length=2, max_length=200)
    price_usd_per_tonne: float = Field(gt=0, le=10_000_000)
    description: str | None = Field(default=None, max_length=2000)
    report_id: int | None = None


class ListingOut(ORM):
    id: int
    company_id: int
    report_id: int | None
    mineral_type: str
    quantity_tonnes: float
    grade_percent: float
    location: str
    price_usd_per_tonne: float
    description: str | None
    status: ListingStatus
    created_at: datetime
    published_at: datetime | None
    company_name: str | None = None
    report_number: str | None = None


class EnquiryIn(BaseModel):
    message: str = Field(min_length=5, max_length=2000)
    quantity_tonnes: float | None = Field(default=None, gt=0)


class EnquiryOut(ORM):
    id: int
    listing_id: int
    buyer_id: int
    message: str
    quantity_tonnes: float | None
    created_at: datetime
    buyer_name: str | None = None
    buyer_email: str | None = None
    buyer_organization: str | None = None
    listing_mineral: str | None = None


class DashboardOut(BaseModel):
    samples_by_status: dict[str, int]
    approved_reports: int
    revoked_reports: int
    active_listings: int
    pending_users: int
    devices: list[DeviceOut]
