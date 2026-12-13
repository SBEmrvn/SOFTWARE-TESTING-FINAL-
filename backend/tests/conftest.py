"""Test fixtures. Tests run against TEST_DATABASE_URL (PostgreSQL) or an in-memory SQLite fallback.

Every test is tagged with the requirement it verifies: @pytest.mark.fr("FR-2.2").
"""
import os

import pytest
from dotenv import load_dotenv
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))
TEST_URL = os.environ.get("TEST_DATABASE_URL", "sqlite://")
os.environ["DATABASE_URL"] = TEST_URL  # never touch the development database
os.environ["BOOTSTRAP_ADMIN_PASSWORD"] = ""

from sqlalchemy import create_engine  # noqa: E402

from app.database import Base, get_db  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import AccountStatus, Role, User  # noqa: E402
from app.security import hash_password  # noqa: E402

if TEST_URL.startswith("sqlite"):
    engine = create_engine(TEST_URL, connect_args={"check_same_thread": False}, poolclass=StaticPool)
else:
    engine = create_engine(TEST_URL)
TestSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
PASSWORD = "Test-Passw0rd!"
_PW_HASH = hash_password(PASSWORD)


def pytest_configure(config):
    config.addinivalue_line("markers", "fr(id): requirement ID the test verifies")


@pytest.fixture(scope="session", autouse=True)
def _schema():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture(autouse=True)
def _clean():
    yield
    with engine.begin() as conn:
        if engine.dialect.name == "postgresql":
            names = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
            conn.execute(text(f"TRUNCATE {names} RESTART IDENTITY CASCADE"))
        else:
            for t in reversed(Base.metadata.sorted_tables):
                conn.execute(t.delete())


@pytest.fixture
def db():
    s = TestSession()
    yield s
    s.close()


@pytest.fixture
def client():
    app = create_app(run_lifespan=False)

    def _get_db():
        s = TestSession()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = _get_db
    with TestClient(app) as c:
        yield c


_counter = {"n": 0}


@pytest.fixture
def make_user(db):
    def _make(role: Role, status: AccountStatus = AccountStatus.ACTIVE, organization: str | None = None) -> User:
        _counter["n"] += 1
        u = User(email=f"user{_counter['n']}@example.com", password_hash=_PW_HASH, full_name=f"{role.value} {_counter['n']}",
                 organization=organization or f"Org {_counter['n']}", role=role, status=status)
        db.add(u)
        db.commit()
        return u

    return _make


@pytest.fixture
def login(client):
    def _login(user: User) -> dict:
        r = client.post("/api/auth/login", json={"email": user.email, "password": PASSWORD})
        assert r.status_code == 200, r.text
        return {"Authorization": f"Bearer {r.json()['access_token']}"}

    return _login


@pytest.fixture
def actors(make_user, login):
    """One logged-in user per role."""
    users = {r: make_user(r) for r in Role}
    return {r: (u, login(u)) for r, u in users.items()}


CASSITERITE = [
    {"element": "Sn", "concentration": 71.5, "unit": "%"},
    {"element": "Fe", "concentration": 2.1, "unit": "%"},
    {"element": "Si", "concentration": 4.0, "unit": "%"},
    {"element": "Ta", "concentration": 3000, "unit": "ppm"},
]


def sample_payload(company_id=None, **over):
    p = {"client_name": "Kivu Mining Ltd", "source_location": "Rutsiro, Western Province", "date_received": "2026-10-01",
         "weight_kg": 2.5, "sample_type": "Ore concentrate"}
    if company_id is not None:
        p["client_company_id"] = company_id
    p.update(over)
    return p


@pytest.fixture
def flow(client, actors):
    """Drives a sample through the lab workflow. Returns helpers that each return the JSON response."""
    tech = actors[Role.TECHNICIAN][1]
    mgr = actors[Role.MANAGER][1]
    company_user = actors[Role.COMPANY][0]

    class Flow:
        def register(self, **over):
            r = client.post("/api/samples", json=sample_payload(company_user.id, **over), headers=tech)
            assert r.status_code == 201, r.text
            return r.json()

        def xrf(self, sample_id, rows=CASSITERITE):
            r = client.post(f"/api/samples/{sample_id}/xrf", json={"measurements": rows}, headers=tech)
            assert r.status_code == 201, r.text
            return r.json()

        def ai(self, sample_id):
            r = client.post(f"/api/samples/{sample_id}/ai-analysis", headers=tech)
            assert r.status_code == 201, r.text
            return r.json()

        def submit(self, sample_id):
            r = client.post(f"/api/samples/{sample_id}/reports", json={}, headers=tech)
            assert r.status_code == 201, r.text
            return r.json()

        def approve(self, report_id):
            r = client.post(f"/api/reports/{report_id}/review", json={"approve": True, "ai_decision": "Accepted"},
                            headers=mgr)
            assert r.status_code == 200, r.text
            return r.json()

        def approved_report(self):
            s = self.register()
            self.xrf(s["id"])
            self.ai(s["id"])
            rep = self.submit(s["id"])
            return self.approve(rep["id"])

    return Flow()
