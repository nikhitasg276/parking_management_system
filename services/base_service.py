"""Base service abstraction and audit logging mixin."""

import logging
from datetime import datetime
from typing import Optional
from models.audit_log import AuditLog
from utils.database import db


class BaseService:
    """Base class providing shared logging and audit trail utilities."""

    def __init__(self, logger: Optional[logging.Logger] = None):
        self._logger = logger or logging.getLogger("smart_parking")

    def log_audit(
        self,
        action: str,
        entity_type: str,
        entity_id: str,
        details: str,
        user_id: Optional[int] = None,
        username: str = "SYSTEM",
        ip_address: str = "127.0.0.1",
    ) -> AuditLog:
        """Create an audit log record inside the current database session."""
        entry = AuditLog(
            user_id=user_id,
            username=username,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id),
            details=details[:500],
            ip_address=ip_address,
            timestamp=datetime.now(),
        )
        db.session.add(entry)
        self._logger.info("[%s] %s (%s=%s): %s", username, action, entity_type, entity_id, details)
        return entry
