"""Rule-based Parking Alert Management System."""

import uuid
from datetime import datetime, timedelta
from typing import Dict, List, Optional
from config import Config
from models.parking_alert import ParkingAlert
from models.parking_record import ParkingRecord
from models.parking_slot import ParkingSlot
from models.payment import Payment
from models.reservation import Reservation
from services.base_service import BaseService
from utils.database import db


class AlertManager(BaseService):
    """Generates, queries, filters, and resolves deterministic parking alerts."""

    ALERT_TYPES = (
        "NO_AVAILABLE_SLOTS",
        "SLOT_MAINTENANCE",
        "EXPIRED_RESERVATION",
        "OVERSTAY_DURATION",
        "PENDING_PAYMENT",
        "FAILED_PAYMENT",
        "DUPLICATE_ENTRY",
        "UNAUTHORIZED_ALLOCATION",
        "INVALID_EXIT",
        "RESERVATION_CONFLICT",
    )

    def create_alert(
        self,
        alert_type: str,
        description: str,
        severity: str = "WARNING",
        related_vehicle: Optional[str] = None,
        slot_id: Optional[int] = None,
        parking_record_id: Optional[int] = None,
        commit: bool = True,
    ) -> ParkingAlert:
        """Create and persist a new parking alert."""
        alert = ParkingAlert(
            alert_code=f"ALT-{uuid.uuid4().hex[:8].upper()}",
            alert_type=alert_type,
            severity=severity,
            related_vehicle=related_vehicle,
            slot_id=slot_id,
            parking_record_id=parking_record_id,
            description=description[:500],
            alert_timestamp=datetime.now(),
            alert_status="OPEN",
        )
        db.session.add(alert)
        if commit:
            db.session.commit()
        self._logger.warning("Alert [%s | %s]: %s", alert_type, severity, description)
        return alert

    def list_alerts(
        self,
        search: str = "",
        alert_type: str = "",
        status: str = "",
    ) -> List[ParkingAlert]:
        """Search and filter parking alerts ordered by newest first."""
        query = ParkingAlert.query
        if alert_type:
            query = query.filter(ParkingAlert.alert_type == alert_type)
        if status:
            query = query.filter(ParkingAlert.alert_status == status)
        if search:
            term = f"%{search.strip()}%"
            query = query.filter(
                db.or_(
                    ParkingAlert.alert_code.ilike(term),
                    ParkingAlert.related_vehicle.ilike(term),
                    ParkingAlert.description.ilike(term),
                    ParkingAlert.alert_type.ilike(term),
                )
            )
        return query.order_by(ParkingAlert.alert_timestamp.desc()).all()

    def resolve_alert(self, alert_id: int, resolved_by: str) -> ParkingAlert:
        """Mark an open alert as resolved."""
        alert = db.session.get(ParkingAlert, alert_id)
        if not alert:
            raise ValueError("Alert record not found.")
        if alert.alert_status == "RESOLVED":
            return alert
        alert.alert_status = "RESOLVED"
        alert.resolved_at = datetime.now()
        alert.resolved_by = resolved_by
        self.log_audit(
            action="RESOLVE_ALERT",
            entity_type="ParkingAlert",
            entity_id=alert.alert_code,
            details=f"Resolved alert {alert.alert_type}",
            username=resolved_by,
        )
        db.session.commit()
        return alert

    def scan_operational_rules(
        self, overstay_hours: int = Config.OVERSTAY_THRESHOLD_HOURS
    ) -> Dict[str, int]:
        """Run rule-based checks for overstays, pending payments, and expired reservations."""
        now = datetime.now()
        generated = {"overstay": 0, "pending_payment": 0, "expired_reservation": 0}

        # 1. Overstayed vehicles
        threshold = now - timedelta(hours=overstay_hours)
        active_overstays = ParkingRecord.query.filter(
            ParkingRecord.record_status == "ACTIVE",
            ParkingRecord.entry_time <= threshold,
        ).all()
        for rec in active_overstays:
            exists = ParkingAlert.query.filter_by(
                alert_type="OVERSTAY_DURATION",
                parking_record_id=rec.id,
                alert_status="OPEN",
            ).first()
            if not exists:
                hours = round((now - rec.entry_time).total_seconds() / 3600.0, 1)
                reg = rec.vehicle.registration_number if rec.vehicle else "UNKNOWN"
                self.create_alert(
                    alert_type="OVERSTAY_DURATION",
                    severity="WARNING",
                    related_vehicle=reg,
                    slot_id=rec.slot_id,
                    parking_record_id=rec.id,
                    description=f"Vehicle {reg} exceeded {overstay_hours}h limit ({hours}h parked).",
                    commit=False,
                )
                generated["overstay"] += 1

        # 2. Pending payments older than 1 hour
        pending_payments = Payment.query.filter(
            Payment.payment_status == "PENDING",
            Payment.payment_date <= now - timedelta(hours=1),
        ).all()
        for pay in pending_payments:
            exists = ParkingAlert.query.filter_by(
                alert_type="PENDING_PAYMENT",
                related_vehicle=pay.vehicle_registration,
                alert_status="OPEN",
            ).first()
            if not exists:
                self.create_alert(
                    alert_type="PENDING_PAYMENT",
                    severity="WARNING",
                    related_vehicle=pay.vehicle_registration,
                    parking_record_id=pay.parking_record_id,
                    description=(
                        f"Pending payment {pay.payment_reference} of ₹{pay.total_amount:.2f} "
                        f"for {pay.vehicle_registration}."
                    ),
                    commit=False,
                )
                generated["pending_payment"] += 1

        # 3. Expired reservations past grace window
        grace_cutoff = now - timedelta(minutes=Config.RESERVATION_GRACE_MINUTES)
        expired_res = Reservation.query.filter(
            Reservation.reservation_status.in_(["CONFIRMED", "PENDING"]),
            Reservation.expected_end_time < grace_cutoff,
        ).all()
        for res in expired_res:
            res.reservation_status = "EXPIRED"
            if res.slot and res.slot.slot_status == "RESERVED":
                res.slot.slot_status = "AVAILABLE"
                res.slot.reservation_status = "NONE"
            self.create_alert(
                alert_type="EXPIRED_RESERVATION",
                severity="INFO",
                related_vehicle=res.vehicle.registration_number if res.vehicle else None,
                slot_id=res.slot_id,
                description=f"Reservation {res.reservation_code} expired and slot released.",
                commit=False,
            )
            generated["expired_reservation"] += 1

        db.session.commit()
        return generated
