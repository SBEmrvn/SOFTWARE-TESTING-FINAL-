"""Seeds the performance database (DATABASE_URL) for ST-11: 20 buyers, 1 company, 1 approved report, 1,000 published listings."""
import os
from datetime import date, datetime, timezone

from sqlalchemy import text

from app.database import Base, SessionLocal, engine
from app.models import (AIAnalysis, AIDecision, AccountStatus, AnalysisReport, ReportStatus, ResultSource, Role, Sample,
                        SampleStatus, User, XRFMeasurement, XRFResultSet)
from app.security import hash_password

PASSWORD = os.environ.get("PERF_PASSWORD", "Perf-Test-Passw0rd")

Base.metadata.drop_all(engine)
Base.metadata.create_all(engine)
pw = hash_password(PASSWORD)
with SessionLocal() as db:
    users = [User(email=f"perfbuyer{i}@example.com", password_hash=pw, full_name=f"Perf Buyer {i}", role=Role.BUYER,
                  status=AccountStatus.ACTIVE) for i in range(1, 21)]
    company = User(email="perfcompany@example.com", password_hash=pw, full_name="Perf Company", organization="Perf Mining",
                   role=Role.COMPANY, status=AccountStatus.ACTIVE)
    tech = User(email="perftech@example.com", password_hash=pw, full_name="Perf Tech", role=Role.TECHNICIAN, status=AccountStatus.ACTIVE)
    db.add_all(users + [company, tech]); db.flush()
    s = Sample(sample_code="OC-2026-000001", client_name="Perf Mining", client_company_id=company.id, source_location="Rutsiro",
               date_received=date(2026, 10, 1), weight_kg=2.5, sample_type="Raw ore", status=SampleStatus.APPROVED, registered_by_id=tech.id)
    rs = XRFResultSet(sample=s, source=ResultSource.MANUAL, measurements=[XRFMeasurement(element="Sn", concentration=71.5, unit="%")])
    db.add(rs); db.flush()
    ai = AIAnalysis(sample_id=s.id, result_set_id=rs.id, suggested_mineral="Cassiterite (tin ore)", confidence=90, model_version="perf",
                    decision=AIDecision.ACCEPTED, final_mineral="Cassiterite (tin ore)")
    db.add(ai); db.flush()
    rep = AnalysisReport(sample_id=s.id, result_set_id=rs.id, ai_analysis_id=ai.id, status=ReportStatus.APPROVED, submitted_by_id=tech.id,
                         reviewed_at=datetime.now(timezone.utc), final_mineral="Cassiterite (tin ore)", report_number="OCR-2026-PERFTEST")
    db.add(rep); db.commit()
    db.execute(text("""
        INSERT INTO listings (company_id, report_id, mineral_type, quantity_tonnes, grade_percent, location, price_usd_per_tonne, status, created_at, published_at)
        SELECT :company, :report, (ARRAY['Cassiterite','Coltan','Wolframite','Beryl'])[1 + g % 4], 1 + (g % 200), 20 + (g % 70),
               'District ' || (g % 30), 5000 + g, 'Published', now(), now()
        FROM generate_series(1, 1000) AS g"""), {"company": company.id, "report": rep.id})
    db.commit()
    print("seeded: 20 buyers, 1,000 published listings")
