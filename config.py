"""Application configuration and predefined rule constants."""

import os
import secrets
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent


def _resolve_database_uri() -> str:
    """Resolve production PostgreSQL/SQLite URI safely from environment variables."""
    raw_url = (os.environ.get("DATABASE_URL") or "").strip()
    if raw_url:
        # Render/Heroku compatibility: SQLAlchemy 2.x requires 'postgresql://'
        if raw_url.startswith("postgres://"):
            return raw_url.replace("postgres://", "postgresql://", 1)
        return raw_url
    sqlite_dir = Path(os.environ.get("PERSISTENT_DATA_DIR") or (BASE_DIR / "instance"))
    sqlite_dir.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{(sqlite_dir / 'parking.db').as_posix()}"


def _resolve_engine_options(db_uri: str) -> dict:
    """Return database-specific SQLAlchemy engine options."""
    if db_uri.startswith("sqlite"):
        return {"connect_args": {"check_same_thread": False, "timeout": 30}}
    return {"pool_pre_ping": True, "pool_recycle": 300}


class Config:
    """Base and production-ready configuration for the Parking Management System."""

    SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
    INSTANCE_DIR = Path(os.environ.get("PERSISTENT_DATA_DIR") or (BASE_DIR / "instance"))
    GENERATED_REPORTS_DIR = BASE_DIR / "generated_reports"
    DATASETS_DIR = BASE_DIR / "datasets"
    LOG_DIR = BASE_DIR / "logs"

    SQLALCHEMY_DATABASE_URI = _resolve_database_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = _resolve_engine_options(SQLALCHEMY_DATABASE_URI)

    # Security & Upload Hardening
    IS_PRODUCTION = (
        os.environ.get("FLASK_ENV", "").lower() == "production"
        or bool(os.environ.get("RENDER"))
        or bool(os.environ.get("RAILWAY_ENVIRONMENT"))
    )
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = (
        os.environ.get("SESSION_COOKIE_SECURE", "").lower() == "true"
        or IS_PRODUCTION
    )
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SECURE = SESSION_COOKIE_SECURE
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5 MB max upload size
    ALLOWED_UPLOAD_EXTENSIONS = {".csv"}

    # Predefined Rule-Based Pricing Configuration (INR)
    DEFAULT_PRICING_RULES = {
        "TWO_WHEELER": {
            "first_hour": 20.0,
            "additional_hour": 10.0,
            "daily_max": 150.0,
            "late_night_surcharge": 15.0,
        },
        "FOUR_WHEELER": {
            "first_hour": 40.0,
            "additional_hour": 20.0,
            "daily_max": 300.0,
            "late_night_surcharge": 30.0,
        },
        "ELECTRIC_VEHICLE": {
            "first_hour": 30.0,
            "additional_hour": 15.0,
            "daily_max": 220.0,
            "late_night_surcharge": 20.0,
        },
        "PREMIUM": {
            "first_hour": 60.0,
            "additional_hour": 30.0,
            "daily_max": 450.0,
            "late_night_surcharge": 45.0,
        },
        "ACCESSIBLE": {
            "first_hour": 20.0,
            "additional_hour": 10.0,
            "daily_max": 120.0,
            "late_night_surcharge": 0.0,
        },
    }

    DEFAULT_DISCOUNT_RULES = {
        "NONE": 0.0,
        "MEMBER_10": 10.0,
        "EV_ECO_15": 15.0,
        "SENIOR_20": 20.0,
        "STAFF_25": 25.0,
    }

    # Rule-Based Operational Settings
    LATE_NIGHT_START_HOUR = 22
    LATE_NIGHT_END_HOUR = 6
    OVERSTAY_THRESHOLD_HOURS = 12
    RESERVATION_GRACE_MINUTES = 15
    DEFAULT_RESERVATION_BOOKING_FEE = 25.0
    CURRENCY_SYMBOL = "₹"

    # Domain Enumerations
    VEHICLE_CATEGORIES = (
        "TWO_WHEELER",
        "FOUR_WHEELER",
        "ELECTRIC_VEHICLE",
        "PREMIUM",
        "ACCESSIBLE",
    )
    SLOT_STATUSES = ("AVAILABLE", "OCCUPIED", "RESERVED", "MAINTENANCE")
    RESERVATION_STATUSES = (
        "CONFIRMED",
        "PENDING",
        "CANCELLED",
        "COMPLETED",
        "EXPIRED",
    )
    PAYMENT_METHODS = ("CASH", "UPI", "CARD", "ONLINE")
    PAYMENT_STATUSES = ("PAID", "PENDING", "FAILED", "REFUNDED")


class TestConfig(Config):
    """Configuration for automated test suite."""

    TESTING = True
    SECRET_KEY = "test-secret-key"
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_ENGINE_OPTIONS = {"connect_args": {"check_same_thread": False}}
    SESSION_COOKIE_SECURE = False
    REMEMBER_COOKIE_SECURE = False
    WTF_CSRF_ENABLED = False
