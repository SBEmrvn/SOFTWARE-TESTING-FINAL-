"""OreConnect API. Swagger docs at /docs (SRS 2.6)."""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select

from .config import get_settings
from .database import Base, SessionLocal, engine
from .models import AccountStatus, Role, User
from .routers import auth, devices, lab, market, public
from .security import hash_password

log = logging.getLogger("oreconnect")


def init_db():
    Base.metadata.create_all(engine)
    s = get_settings()
    with SessionLocal() as db:
        if s.bootstrap_admin_password and db.scalar(select(User.id).where(User.role == Role.ADMIN)) is None:
            db.add(User(email=s.bootstrap_admin_email.lower(), password_hash=hash_password(s.bootstrap_admin_password),
                        full_name="System Administrator", role=Role.ADMIN, status=AccountStatus.ACTIVE))
            db.commit()
            log.warning("Created bootstrap administrator %s", s.bootstrap_admin_email)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    gateway = None
    s = get_settings()
    if s.mqtt_enabled:
        from .iot.gateway import MQTTGateway

        gateway = MQTTGateway(SessionLocal, s.mqtt_host, s.mqtt_port, s.mqtt_topic)
        gateway.start()
    yield
    if gateway:
        gateway.stop()


def create_app(run_lifespan: bool = True) -> FastAPI:
    app = FastAPI(
        title="OreConnect API",
        version="1.0.0",
        description="Mineral analysis, verification and trading platform. Requirement IDs (FR-x.y) are noted per endpoint group.",
        lifespan=lifespan if run_lifespan else None,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[o.strip() for o in get_settings().cors_origins.split(",") if o.strip()],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def security_headers(request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    for r in (auth.router, lab.router, devices.router, market.router, public.router):
        app.include_router(r)

    @app.get("/api/health", tags=["Health"])
    def health():
        return {"status": "ok"}

    return app


app = create_app()
