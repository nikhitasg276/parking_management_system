"""AuditLog database model."""

from datetime import datetime
from utils.database import db


class AuditLog(db.Model):
    """Records immutable audit trail entries for critical system actions."""

    __tablename__ = "audit_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True, index=True)
    username = db.Column(db.String(60), nullable=False, default="SYSTEM")
    action = db.Column(db.String(80), nullable=False, index=True)
    entity_type = db.Column(db.String(40), nullable=True)
    entity_id = db.Column(db.String(40), nullable=True)
    details = db.Column(db.String(500), nullable=True)
    ip_address = db.Column(db.String(45), nullable=True)
    timestamp = db.Column(db.DateTime, nullable=False, default=datetime.now, index=True)

    user = db.relationship("User", back_populates="audit_logs")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "username": self.username,
            "action": self.action,
            "entity_type": self.entity_type or "-",
            "entity_id": self.entity_id or "-",
            "details": self.details or "",
            "timestamp": self.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
        }
