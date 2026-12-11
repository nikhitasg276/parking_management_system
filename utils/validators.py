"""Input validation utilities and custom domain exceptions."""

import re
from datetime import datetime, date
from typing import Tuple


class ValidationError(ValueError):
    """Raised when user or system input fails domain validation."""


class DomainRuleError(RuntimeError):
    """Raised when a business rule or constraint prevents an operation."""


VEHICLE_REG_PATTERN = re.compile(r"^[A-Z0-9][A-Z0-9\-\s]{3,14}[A-Z0-9]$")
PHONE_PATTERN = re.compile(r"^\+?[0-9]{10,15}$")
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def normalize_registration_number(reg_no: str) -> str:
    """Normalize vehicle registration number to uppercase without extra spaces."""
    if not reg_no or not isinstance(reg_no, str):
        raise ValidationError("Vehicle registration number is required.")
    cleaned = re.sub(r"\s+", "", reg_no.strip().upper())
    if not VEHICLE_REG_PATTERN.match(cleaned):
        raise ValidationError(
            "Invalid vehicle registration format (use 5-16 alphanumeric characters, e.g., KA01AB1234)."
        )
    return cleaned


def validate_phone(phone: str) -> str:
    """Validate and clean contact phone number."""
    if not phone or not isinstance(phone, str):
        raise ValidationError("Contact number is required.")
    cleaned = re.sub(r"[\s\-()]", "", phone.strip())
    if not PHONE_PATTERN.match(cleaned):
        raise ValidationError("Contact number must contain 10 to 15 digits.")
    return cleaned


def validate_email(email: str) -> str:
    """Validate and normalize email address."""
    if not email or not isinstance(email, str):
        raise ValidationError("Email address is required.")
    cleaned = email.strip().lower()
    if not EMAIL_PATTERN.match(cleaned):
        raise ValidationError("Invalid email address format.")
    return cleaned


def validate_positive_float(value, field_name: str = "Value") -> float:
    """Validate that a numeric value is non-negative/positive."""
    try:
        num = float(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"{field_name} must be a valid number.") from exc
    if num <= 0:
        raise ValidationError(f"{field_name} must be greater than zero.")
    return round(num, 2)


def validate_non_negative_float(value, field_name: str = "Value") -> float:
    """Validate that a numeric value is >= 0."""
    try:
        num = float(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"{field_name} must be a valid number.") from exc
    if num < 0:
        raise ValidationError(f"{field_name} cannot be negative.")
    return round(num, 2)


def validate_time_window(
    res_date: date, start_time_str: str, end_time_str: str
) -> Tuple[datetime, datetime]:
    """Parse and validate reservation date and start/end time window."""
    try:
        start_t = datetime.strptime(start_time_str.strip(), "%H:%M").time()
        end_t = datetime.strptime(end_time_str.strip(), "%H:%M").time()
    except ValueError as exc:
        raise ValidationError("Time must be formatted as HH:MM.") from exc

    start_dt = datetime.combine(res_date, start_t)
    end_dt = datetime.combine(res_date, end_t)
    if end_dt <= start_dt:
        raise ValidationError("Expected exit time must be after entry time.")
    duration_minutes = (end_dt - start_dt).total_seconds() / 60.0
    if duration_minutes < 30:
        raise ValidationError("Minimum reservation duration is 30 minutes.")
    if duration_minutes > 24 * 60:
        raise ValidationError("Maximum single reservation duration is 24 hours.")
    return start_dt, end_dt
