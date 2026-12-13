"""Shared fixtures for the Software Testing Techniques test suite (IDs follow the testing plan).

Run from backend/:
    python -m pytest tests_stt -p no:cacheprovider --rootdir . -o pythonpath=". tests_stt"

Every test's ID, outcome, recorded actual result and failure message are written to
tests_stt/results/<run-name>.json (run name from env STT_RUN, default "run"). The report is built from those files.
"""
import json
import os
import socket
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import pytest
from dotenv import load_dotenv
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

load_dotenv(Path(__file__).resolve().parent.parent / ".env")
TEST_URL = os.environ["TEST_DATABASE_URL"]          # PostgreSQL database oreconnect_test
os.environ["DATABASE_URL"] = TEST_URL               # the app under test uses the test database only
os.environ["BOOTSTRAP_ADMIN_PASSWORD"] = ""

from app.database import Base, get_db  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import AccountStatus, Role, User  # noqa: E402
from app.security import hash_password  # noqa: E402

engine = create_engine(TEST_URL)
TestSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
PASSWORD = "Stt-Test-Passw0rd"
_PW_HASH = hash_password(PASSWORD)
RESULTS_DIR = Path(__file__).resolve().parent / "results"


# ----------------------------------------------------------------------------- result recorder
_records: list[dict] = []


def pytest_runtest_logreport(report):
    if report.when == "call" or (report.when == "setup" and report.outcome != "passed"):
        name = report.nodeid.split("::")[-1]
        test_id = name.split("_")[1] + "-" + name.split("_")[2] if name.startswith("test_") else name
        props = dict(report.user_properties)
        status = {"passed": "PASS", "failed": "FAIL", "skipped": "BLOCKED"}[report.outcome]
        message = ""
        if report.outcome == "failed":
            message = str(report.longrepr.reprcrash.message) if hasattr(report.longrepr, "reprcrash") else str(report.longrepr)
        elif report.outcome == "skipped":
            message = report.longrepr[2] if isinstance(report.longrepr, tuple) else str(report.longrepr)
        _records.append({
            "id": test_id,
            "test": name,
            "file": report.nodeid.split("::")[0],
            "status": status,
            "actual": props.get("actual", ""),
            "message": message[:600],
            "seconds": round(report.duration, 3),
        })


def pytest_sessionfinish(session, exitstatus):
    RESULTS_DIR.mkdir(exist_ok=True)
    run = os.environ.get("STT_RUN", "run")
    payload = {
        "run": run,
        "finished_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "build": os.popen("git rev-parse --short HEAD").read().strip(),
        "results": _records,
    }
    (RESULTS_DIR / f"{run}.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")


# ----------------------------------------------------------------------------- database
@pytest.fixture(scope="session", autouse=True)
def _schema():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield


@pytest.fixture(autouse=True)
def _clean():
    yield
    with engine.begin() as conn:
        conn.execute(text("SET LOCAL lock_timeout = '15s'"))  # fail fast instead of hanging if a session was left open
        names = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
        conn.execute(text(f"TRUNCATE {names} RESTART IDENTITY CASCADE"))


def peek(fn):
    """Runs fn(session) in a fresh session and always closes it (used to check what the database really holds)."""
    s = TestSession()
    try:
        return fn(s)
    finally:
        s.close()


@pytest.fixture
def db():
    s = TestSession()
    yield s
    s.close()


def _override_db():
    s = TestSession()
    try:
        yield s
    finally:
        s.close()


@pytest.fixture
def client():
    app = create_app(run_lifespan=False)
    app.dependency_overrides[get_db] = _override_db
    with TestClient(app) as c:
        yield c


# ----------------------------------------------------------------------------- live server (real HTTP, threads)
def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="session")
def live_server():
    """Runs the real app with uvicorn on a free port (used where real concurrency is needed)."""
    import uvicorn

    port = _free_port()
    app = create_app(run_lifespan=False)
    app.dependency_overrides[get_db] = _override_db
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=5)


# ----------------------------------------------------------------------------- users and helpers
_counter = {"n": 0}


@pytest.fixture
def make_user(db):
    def _make(role: Role, status: AccountStatus = AccountStatus.ACTIVE, organization: str | None = None) -> User:
        _counter["n"] += 1
        u = User(email=f"stt{_counter['n']}@example.com", password_hash=_PW_HASH, full_name=f"{role.value} {_counter['n']}",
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
    users = {r: make_user(r) for r in Role}
    return {r: (u, login(u)) for r, u in users.items()}


CASSITERITE = [
    {"element": "Sn", "concentration": 71.5, "unit": "%"},
    {"element": "Fe", "concentration": 2.1, "unit": "%"},
    {"element": "Si", "concentration": 4.0, "unit": "%"},
    {"element": "Ta", "concentration": 3000, "unit": "ppm"},
]


def sample_payload(company_id=None, **over):
    p = {"client_name": "Kivu Mining Ltd", "source_location": "Rutsiro", "date_received": "2026-10-01",
         "weight_kg": 2.5, "sample_type": "Ore concentrate"}
    if company_id is not None:
        p["client_company_id"] = company_id
    p.update(over)
    return p


@pytest.fixture
def flow(client, actors):
    tech = actors[Role.TECHNICIAN][1]
    mgr = actors[Role.MANAGER][1]
    company_user = actors[Role.COMPANY][0]

    class Flow:
        def register(self, **over):
            r = client.post("/api/samples", json=sample_payload(company_user.id, **over), headers=tech)
            assert r.status_code == 201, r.text
            return r.json()

        def xrf(self, sid, rows=CASSITERITE):
            r = client.post(f"/api/samples/{sid}/xrf", json={"measurements": rows}, headers=tech)
            assert r.status_code == 201, r.text
            return r.json()

        def ai(self, sid):
            r = client.post(f"/api/samples/{sid}/ai-analysis", headers=tech)
            assert r.status_code == 201, r.text
            return r.json()

        def submit(self, sid):
            r = client.post(f"/api/samples/{sid}/reports", json={}, headers=tech)
            assert r.status_code == 201, r.text
            return r.json()

        def approve(self, rid, decision="Accepted", mineral=None):
            body = {"approve": True, "ai_decision": decision}
            if mineral:
                body["final_mineral"] = mineral
            r = client.post(f"/api/reports/{rid}/review", json=body, headers=mgr)
            assert r.status_code == 200, r.text
            return r.json()

        def submitted(self, **over):
            s = self.register(**over)
            self.xrf(s["id"])
            self.ai(s["id"])
            return s, self.submit(s["id"])

        def approved_report(self):
            _, rep = self.submitted()
            return self.approve(rep["id"])

    return Flow()
