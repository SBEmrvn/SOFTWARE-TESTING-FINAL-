"""FR-1.1 authentication and FR-1.2 / FR-1.4 user administration."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import AccountStatus, Role, User
from ..schemas import AdminUserCreate, LoginIn, SignupIn, TokenOut, UserOut, UserUpdate
from ..security import create_access_token, get_current_user, hash_password, require_roles, verify_password

router = APIRouter(prefix="/api", tags=["Users and access (FR-1)"])
admin_only = require_roles(Role.ADMIN)
# A real hash so failed logins for unknown emails take as long as wrong passwords.
_DUMMY_HASH = hash_password("timing-equaliser")


def _email_taken(db: Session, email: str) -> bool:
    return db.scalar(select(User.id).where(func.lower(User.email) == email.lower())) is not None


@router.post("/auth/login", response_model=TokenOut)
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(func.lower(User.email) == body.email.lower()))
    ok = verify_password(body.password, user.password_hash if user else _DUMMY_HASH)
    if not user or not ok:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Incorrect email or password")
    if user.status == AccountStatus.PENDING:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Your account is waiting for Administrator approval")
    if user.status == AccountStatus.SUSPENDED:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Your account has been suspended")
    return TokenOut(access_token=create_access_token(user), user=UserOut.model_validate(user))


@router.post("/auth/signup", response_model=UserOut, status_code=201)
def signup(body: SignupIn, db: Session = Depends(get_db)):
    """Anyone can request an account; it stays Pending until an Administrator approves it (FR-1.4)."""
    if _email_taken(db, body.email):
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists")
    user = User(
        email=body.email.lower(), password_hash=hash_password(body.password), full_name=body.full_name,
        organization=body.organization, phone=body.phone, role=body.requested_role, status=AccountStatus.PENDING,
    )
    db.add(user)
    db.commit()
    return user


@router.get("/auth/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


@router.get("/users", response_model=list[UserOut])
def list_users(status_filter: AccountStatus | None = None, role: Role | None = None,
               db: Session = Depends(get_db), _: User = Depends(admin_only)):
    q = select(User).order_by(User.created_at.desc())
    if status_filter:
        q = q.where(User.status == status_filter)
    if role:
        q = q.where(User.role == role)
    return db.scalars(q).all()


@router.post("/users", response_model=UserOut, status_code=201)
def create_user(body: AdminUserCreate, db: Session = Depends(get_db), _: User = Depends(admin_only)):
    if _email_taken(db, body.email):
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with this email already exists")
    user = User(
        email=body.email.lower(), password_hash=hash_password(body.password), full_name=body.full_name,
        organization=body.organization, phone=body.phone, role=body.role, status=AccountStatus.ACTIVE,
    )
    db.add(user)
    db.commit()
    return user


@router.patch("/users/{user_id}", response_model=UserOut)
def update_user(user_id: int, body: UserUpdate, db: Session = Depends(get_db), admin: User = Depends(admin_only)):
    """FR-1.4 approve (status=Active), suspend (status=Suspended) or change role (FR-1.2: exactly one role)."""
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(404, "User not found")
    if user.id == admin.id and (body.status not in (None, AccountStatus.ACTIVE) or body.role not in (None, Role.ADMIN)):
        raise HTTPException(400, "You cannot suspend or demote your own account")
    if body.role is not None:
        user.role = body.role
    if body.status is not None:
        user.status = body.status
    db.commit()
    return user


@router.get("/companies", response_model=list[UserOut])
def list_companies(db: Session = Depends(get_db),
                   _: User = Depends(require_roles(Role.TECHNICIAN, Role.MANAGER, Role.ADMIN))):
    """Active Mining Company accounts, used to link a sample to its client."""
    return db.scalars(
        select(User).where(User.role == Role.COMPANY, User.status == AccountStatus.ACTIVE).order_by(User.organization)
    ).all()
