"""FR-1 User and Access Management."""
import pytest

from app.models import AccountStatus, Role, User
from conftest import PASSWORD

fr = pytest.mark.fr


@fr("FR-1.1")
def test_login_with_valid_email_and_password_returns_token(client, make_user):
    u = make_user(Role.BUYER)
    r = client.post("/api/auth/login", json={"email": u.email, "password": PASSWORD})
    assert r.status_code == 200
    assert r.json()["access_token"] and r.json()["user"]["role"] == "Buyer"


@fr("FR-1.1")
def test_login_email_is_case_insensitive(client, make_user):
    u = make_user(Role.BUYER)
    assert client.post("/api/auth/login", json={"email": u.email.upper(), "password": PASSWORD}).status_code == 200


@fr("FR-1.1")
@pytest.mark.parametrize("email,password", [("user@example.com", "wrong"), ("nobody@example.com", PASSWORD)])
def test_login_rejects_wrong_password_or_unknown_email(client, make_user, email, password):
    make_user(Role.BUYER)
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 401
    assert r.json()["detail"] == "Incorrect email or password"


@fr("FR-1.1")
def test_login_rejects_malformed_email(client):
    assert client.post("/api/auth/login", json={"email": "not-an-email", "password": "x"}).status_code == 422


@fr("FR-1.1")
def test_passwords_are_stored_hashed(client, db):
    client.post("/api/auth/signup", json={"email": "new@example.com", "password": "Sup3rSecret!", "full_name": "New User",
                                          "requested_role": "Buyer"})
    stored = db.query(User).filter_by(email="new@example.com").one().password_hash
    assert "Sup3rSecret!" not in stored and stored.startswith("$2")


@fr("FR-1.1")
def test_protected_endpoint_requires_token(client):
    assert client.get("/api/samples").status_code == 401
    assert client.get("/api/samples", headers={"Authorization": "Bearer garbage"}).status_code == 401


@fr("FR-1.2")
def test_signup_creates_pending_account_with_one_role(client):
    r = client.post("/api/auth/signup", json={"email": "c@example.com", "password": "Passw0rd!!", "full_name": "Co",
                                              "requested_role": "Mining Company", "organization": "Kivu Mining"})
    assert r.status_code == 201
    assert r.json()["status"] == "Pending" and r.json()["role"] == "Mining Company"


@fr("FR-1.2")
def test_signup_cannot_request_administrator_role(client):
    r = client.post("/api/auth/signup", json={"email": "x@example.com", "password": "Passw0rd!!", "full_name": "X",
                                              "requested_role": "Administrator"})
    assert r.status_code == 422


@fr("FR-1.2")
def test_signup_rejects_invalid_role_and_duplicate_email(client, make_user):
    u = make_user(Role.BUYER)
    assert client.post("/api/auth/signup", json={"email": "y@example.com", "password": "Passw0rd!!", "full_name": "Y",
                                                 "requested_role": "Superuser"}).status_code == 422
    assert client.post("/api/auth/signup", json={"email": u.email, "password": "Passw0rd!!", "full_name": "Yves",
                                                 "requested_role": "Buyer"}).status_code == 409


@fr("FR-1.2")
def test_admin_creates_user_with_role(client, actors):
    admin = actors[Role.ADMIN][1]
    r = client.post("/api/users", headers=admin, json={"email": "tech2@example.com", "password": "Passw0rd!!",
                                                       "full_name": "Tech Two", "role": "Lab Technician"})
    assert r.status_code == 201 and r.json()["role"] == "Lab Technician" and r.json()["status"] == "Active"


@fr("FR-1.3")
@pytest.mark.parametrize("role,method,path,expected", [
    (Role.BUYER, "post", "/api/samples", 403),
    (Role.COMPANY, "get", "/api/samples", 403),
    (Role.MANAGER, "post", "/api/samples", 403),
    (Role.TECHNICIAN, "get", "/api/users", 403),
    (Role.TECHNICIAN, "post", "/api/devices", 403),
    (Role.BUYER, "get", "/api/dashboard", 403),
    (Role.TECHNICIAN, "post", "/api/reports/1/review", 403),
    (Role.BUYER, "post", "/api/listings", 403),
    (Role.COMPANY, "get", "/api/listings", 403),
    (Role.ADMIN, "get", "/api/listings", 403),
])
def test_role_not_allowed_is_blocked(client, actors, role, method, path, expected):
    r = client.request(method.upper(), path, headers=actors[role][1], json={} if method == "post" else None)
    assert r.status_code == expected


@fr("FR-1.4")
def test_pending_user_cannot_login_until_approved(client, actors, make_user):
    u = make_user(Role.BUYER, status=AccountStatus.PENDING)
    r = client.post("/api/auth/login", json={"email": u.email, "password": PASSWORD})
    assert r.status_code == 403 and "approval" in r.json()["detail"]
    r = client.patch(f"/api/users/{u.id}", json={"status": "Active"}, headers=actors[Role.ADMIN][1])
    assert r.status_code == 200
    assert client.post("/api/auth/login", json={"email": u.email, "password": PASSWORD}).status_code == 200


@fr("FR-1.4")
def test_suspension_blocks_existing_token_immediately(client, actors):
    buyer, headers = actors[Role.BUYER]
    assert client.get("/api/auth/me", headers=headers).status_code == 200
    client.patch(f"/api/users/{buyer.id}", json={"status": "Suspended"}, headers=actors[Role.ADMIN][1])
    assert client.get("/api/auth/me", headers=headers).status_code == 401
    r = client.post("/api/auth/login", json={"email": buyer.email, "password": PASSWORD})
    assert r.status_code == 403


@fr("FR-1.4")
def test_admin_changes_role(client, actors):
    tech, tech_headers = actors[Role.TECHNICIAN]
    r = client.patch(f"/api/users/{tech.id}", json={"role": "Lab Manager"}, headers=actors[Role.ADMIN][1])
    assert r.json()["role"] == "Lab Manager"
    # New role applies to the next request; technician-only features are now blocked.
    assert client.post("/api/samples", json={}, headers=tech_headers).status_code == 403


@fr("FR-1.4")
def test_admin_cannot_suspend_self(client, actors):
    admin, headers = actors[Role.ADMIN]
    assert client.patch(f"/api/users/{admin.id}", json={"status": "Suspended"}, headers=headers).status_code == 400


@fr("FR-1.5")
def test_admin_dashboard_counts(client, actors, flow):
    flow.approved_report()
    flow.register()
    client.post("/api/devices", json={"device_id": "XRF-01", "name": "Niton XL5"}, headers=actors[Role.ADMIN][1])
    d = client.get("/api/dashboard", headers=actors[Role.ADMIN][1]).json()
    assert d["samples_by_status"]["Approved"] == 1 and d["samples_by_status"]["Received"] == 1
    assert d["approved_reports"] == 1 and d["active_listings"] == 0
    assert d["devices"][0]["device_id"] == "XRF-01" and d["devices"][0]["active"] is True
