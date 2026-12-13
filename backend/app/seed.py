"""Create one demo account per role (development only).

    python -m app.seed

Accounts use the password in DEMO_PASSWORD from backend/.env. Existing emails are skipped.
"""
import os

from dotenv import load_dotenv
from sqlalchemy import select

from .config import BACKEND_DIR
from .database import SessionLocal
from .main import init_db
from .models import AccountStatus, Role, User
from .security import hash_password

DEMO_USERS = [
    ("tech@oreconnect.example.com", "Aline Uwase", "Kigali Minerals Lab", Role.TECHNICIAN),
    ("manager@oreconnect.example.com", "Jean Habimana", "Kigali Minerals Lab", Role.MANAGER),
    ("company@oreconnect.example.com", "Eric Mugisha", "Rutsiro Tin Mining Ltd", Role.COMPANY),
    ("buyer@oreconnect.example.com", "Grace Mensah", "Accra Metals Trading", Role.BUYER),
]


def main():
    load_dotenv(BACKEND_DIR / ".env")
    password = os.environ.get("DEMO_PASSWORD")
    if not password:
        raise SystemExit("Set DEMO_PASSWORD in backend/.env first")
    init_db()
    with SessionLocal() as db:
        for email, name, org, role in DEMO_USERS:
            if db.scalar(select(User.id).where(User.email == email)):
                continue
            db.add(User(email=email, full_name=name, organization=org, role=role, status=AccountStatus.ACTIVE,
                        password_hash=hash_password(password)))
            print("created", role.value, email)
        db.commit()


if __name__ == "__main__":
    main()
