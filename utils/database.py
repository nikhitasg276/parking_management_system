"""SQLAlchemy database instance and transaction context helpers."""

from contextlib import contextmanager
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager

db = SQLAlchemy()
login_manager = LoginManager()
login_manager.login_view = "auth.login"
login_manager.login_message_category = "warning"


@contextmanager
def db_transaction():
    """Context manager providing safe atomic database transactions."""
    try:
        yield db.session
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise
