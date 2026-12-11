"""User database model with Flask-Login and secure password hashing."""

from datetime import datetime
from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash
from utils.database import db, login_manager


class User(UserMixin, db.Model):
    """Represents a system administrator or standard registered driver."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    username = db.Column(db.String(60), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    phone = db.Column(db.String(20), nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="USER", index=True)
    is_active_account = db.Column(db.Boolean, nullable=False, default=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.now)

    vehicles = db.relationship("Vehicle", back_populates="owner_account", lazy="dynamic")
    reservations = db.relationship("Reservation", back_populates="user", lazy="dynamic")
    payments = db.relationship("Payment", back_populates="user", lazy="dynamic")
    audit_logs = db.relationship("AuditLog", back_populates="user", lazy="dynamic")

    def set_password(self, raw_password: str) -> None:
        """Hash and store password securely using Werkzeug PBKDF2/scrypt."""
        if not raw_password or len(raw_password) < 6:
            raise ValueError("Password must be at least 6 characters long.")
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        """Verify plaintext password against stored hash."""
        return check_password_hash(self.password_hash, raw_password)

    @property
    def is_admin(self) -> bool:
        return self.role.upper() == "ADMIN"

    @property
    def is_active(self) -> bool:
        return self.is_active_account

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "full_name": self.full_name,
            "username": self.username,
            "email": self.email,
            "phone": self.phone,
            "role": self.role,
            "is_active_account": self.is_active_account,
            "created_at": self.created_at.strftime("%Y-%m-%d %H:%M"),
        }


@login_manager.user_loader
def load_user(user_id: str):
    """Flask-Login callback to reload a user from the session."""
    return db.session.get(User, int(user_id))
