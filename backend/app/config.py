"""Application settings, loaded from environment variables / backend/.env."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore")

    database_url: str = "postgresql+psycopg://postgres:postgres@localhost:5432/oreconnect"
    secret_key: str = "change-me"
    access_token_minutes: int = 480
    # Base URL of the web client; encoded in report QR codes (FR-6.3 / FR-6.4).
    public_base_url: str = "http://localhost:5173"
    cors_origins: str = "http://localhost:5173"

    # IoT gateway (FR-5.2). Off by default so the API runs without a broker.
    mqtt_enabled: bool = False
    mqtt_host: str = "localhost"
    mqtt_port: int = 1883
    mqtt_topic: str = "oreconnect/devices/+/results"

    # Initial administrator created on first start if no admin exists.
    bootstrap_admin_email: str = "admin@oreconnect.example.com"
    bootstrap_admin_password: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
