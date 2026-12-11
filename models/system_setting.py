"""SystemSetting database model for persisted rule-based configuration."""

from datetime import datetime
from utils.database import db


class SystemSetting(db.Model):
    """Key-value store for configurable pricing and operational rules."""

    __tablename__ = "system_settings"

    id = db.Column(db.Integer, primary_key=True)
    setting_key = db.Column(db.String(80), unique=True, nullable=False, index=True)
    setting_value = db.Column(db.String(500), nullable=False)
    description = db.Column(db.String(255), nullable=True)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=datetime.now, onupdate=datetime.now
    )
