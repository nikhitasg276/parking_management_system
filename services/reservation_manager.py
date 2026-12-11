"""ReservationManager: Conflict-free advance parking slot reservation engine."""

import uuid
from datetime import date, datetime
from typing import List, Optional
from config import Config
from models.parking_slot import ParkingSlot
from models.reservation import Reservation
from models.vehicle import Vehicle
from services.alert_manager import AlertManager
from services.base_service import BaseService
from services.payment_manager import PaymentManager
from utils.database import db
from utils.validators import DomainRuleError, ValidationError, validate_time_window


class ReservationManager(BaseService):
    """Handles slot reservations, overlap prevention, cancellation, and expiry."""

    def __init__(
        self,
        alert_manager: Optional[AlertManager] = None,
        payment_manager: Optional[PaymentManager] = None,
    ):
        super().__init__()
        self._alert_manager = alert_manager or AlertManager()
        self._payment_manager = payment_manager or PaymentManager(self._alert_manager)

    def has_overlapping_reservation(
        self,
        slot_id: int,
        start_dt: datetime,
        end_dt: datetime,
        exclude_reservation_id: Optional[int] = None,
    ) -> bool:
        """Check whether an active reservation overlaps [start_dt, end_dt) on slot_id."""
        query = Reservation.query.filter(
            Reservation.slot_id == slot_id,
            Reservation.reservation_status.in_(["CONFIRMED", "PENDING"]),
            Reservation.start_time < end_dt,
            Reservation.expected_end_time > start_dt,
        )
        if exclude_reservation_id:
            query = query.filter(Reservation.id != exclude_reservation_id)
        return query.first() is not None

    def find_available_slots_for_window(
        self,
        vehicle_category: str,
        res_date: date,
        start_time_str: str,
        end_time_str: str,
        preferred_zone: str = "",
    ) -> List[ParkingSlot]:
        """Return slots compatible with category that are free during the requested window."""
        start_dt, end_dt = validate_time_window(res_date, start_time_str, end_time_str)
        cat = (vehicle_category or "").strip().upper()
        if cat not in Config.VEHICLE_CATEGORIES:
            raise ValidationError(f"Unsupported vehicle category: {cat}")

        query = ParkingSlot.query.filter(
            ParkingSlot.vehicle_category == cat,
            ParkingSlot.slot_status != "MAINTENANCE",
        )
        if preferred_zone:
            query = query.filter(ParkingSlot.parking_zone == preferred_zone.strip())

        candidates = query.order_by(
            ParkingSlot.parking_floor.asc(), ParkingSlot.slot_number.asc()
        ).all()

        return [
            slot
            for slot in candidates
            if slot.slot_status != "OCCUPIED"
            and not self.has_overlapping_reservation(slot.id, start_dt, end_dt)
        ]

    def create_reservation(
        self,
        user_id: int,
        vehicle_id: int,
        res_date_str: str,
        start_time_str: str,
        end_time_str: str,
        vehicle_category: str,
        preferred_zone: str = "",
        slot_id: Optional[int] = None,
        payment_method: str = "UPI",
        actor: str = "USER",
    ) -> Reservation:
        """Create a validated, conflict-free reservation with booking payment."""
        try:
            res_date = datetime.strptime(res_date_str.strip(), "%Y-%m-%d").date()
        except ValueError as exc:
            raise ValidationError("Reservation date must be YYYY-MM-DD.") from exc

        if res_date < datetime.now().date():
            raise ValidationError("Cannot create a reservation for a past date.")

        start_dt, end_dt = validate_time_window(res_date, start_time_str, end_time_str)
        if end_dt <= datetime.now():
            raise ValidationError("Reservation end time must be in the future.")

        vehicle = db.session.get(Vehicle, vehicle_id)
        if not vehicle:
            raise ValidationError("Selected vehicle not found.")

        cat = (vehicle_category or vehicle.vehicle_type).strip().upper()
        if cat != vehicle.vehicle_type:
            raise ValidationError(
                f"Vehicle {vehicle.registration_number} is registered as {vehicle.vehicle_type}, not {cat}."
            )

        if slot_id:
            slot = db.session.get(ParkingSlot, int(slot_id))
            if not slot:
                raise ValidationError("Selected parking slot does not exist.")
            if slot.slot_status == "MAINTENANCE":
                raise DomainRuleError(f"Slot {slot.slot_number} is under maintenance.")
            if slot.slot_status == "OCCUPIED":
                raise DomainRuleError(f"Slot {slot.slot_number} is currently occupied.")
            if slot.vehicle_category != cat:
                raise DomainRuleError(
                    f"Slot {slot.slot_number} is for {slot.vehicle_category}, incompatible with {cat}."
                )
            if self.has_overlapping_reservation(slot.id, start_dt, end_dt):
                self._alert_manager.create_alert(
                    alert_type="RESERVATION_CONFLICT",
                    severity="WARNING",
                    related_vehicle=vehicle.registration_number,
                    slot_id=slot.id,
                    description=(
                        f"Overlapping reservation attempt for slot {slot.slot_number} "
                        f"on {res_date} ({start_time_str}-{end_time_str})."
                    ),
                    commit=True,
                )
                raise DomainRuleError(
                    f"Slot {slot.slot_number} already has a conflicting reservation during that window."
                )
        else:
            available = self.find_available_slots_for_window(
                cat, res_date, start_time_str, end_time_str, preferred_zone
            )
            if not available:
                available = self.find_available_slots_for_window(
                    cat, res_date, start_time_str, end_time_str, ""
                )
            if not available:
                raise DomainRuleError(
                    f"No {cat.replace('_', ' ').title()} slots are available for that time window."
                )
            slot = available[0]

        hours = max(1.0, (end_dt - start_dt).total_seconds() / 3600.0)
        booking_amount = round(Config.DEFAULT_RESERVATION_BOOKING_FEE + (hours * 5.0), 2)

        reservation = Reservation(
            reservation_code=f"RES-{uuid.uuid4().hex[:8].upper()}",
            user_id=user_id,
            vehicle_id=vehicle.id,
            slot_id=slot.id,
            reservation_date=res_date,
            start_time=start_dt,
            expected_end_time=end_dt,
            reservation_status="CONFIRMED",
            booking_amount=booking_amount,
            payment_status="PAID",
        )
        db.session.add(reservation)
        db.session.flush()

        # Immediately mark slot RESERVED if reservation is for today and currently available
        if res_date == datetime.now().date() and slot.slot_status == "AVAILABLE":
            slot.slot_status = "RESERVED"
            slot.reservation_status = "RESERVED"

        self._payment_manager.create_payment(
            vehicle_registration=vehicle.registration_number,
            total_amount=booking_amount,
            reservation_id=reservation.id,
            user_id=user_id,
            ticket_id=reservation.reservation_code,
            slot_number=slot.slot_number,
            duration_display=f"{round(hours, 1)}h (Booking)",
            base_amount=booking_amount,
            payment_method=payment_method,
            payment_status="PAID",
            commit=False,
        )
        self.log_audit(
            action="CREATE_RESERVATION",
            entity_type="Reservation",
            entity_id=reservation.reservation_code,
            details=f"Reserved {slot.slot_number} for {vehicle.registration_number} ({start_time_str}-{end_time_str})",
            user_id=user_id,
            username=actor,
        )
        db.session.commit()
        return reservation

    def cancel_reservation(self, reservation_id: int, actor_user_id: int, is_admin: bool, actor: str) -> Reservation:
        """Cancel a reservation, release slot if reserved, and refund eligible payment."""
        res = db.session.get(Reservation, reservation_id)
        if not res:
            raise ValidationError("Reservation not found.")
        if not is_admin and res.user_id != actor_user_id:
            raise DomainRuleError("You are not authorized to cancel this reservation.")
        if res.reservation_status in ("CANCELLED", "COMPLETED", "EXPIRED"):
            raise DomainRuleError(f"Reservation is already {res.reservation_status}.")

        res.reservation_status = "CANCELLED"
        if res.slot and res.slot.slot_status == "RESERVED":
            other_active = Reservation.query.filter(
                Reservation.slot_id == res.slot_id,
                Reservation.id != res.id,
                Reservation.reservation_date == datetime.now().date(),
                Reservation.reservation_status == "CONFIRMED",
            ).first()
            if not other_active:
                res.slot.slot_status = "AVAILABLE"
                res.slot.reservation_status = "NONE"

        if res.payment and res.payment.payment_status == "PAID":
            res.payment.payment_status = "REFUNDED"
            res.payment_status = "REFUNDED"

        self.log_audit(
            action="CANCEL_RESERVATION",
            entity_type="Reservation",
            entity_id=res.reservation_code,
            details=f"Cancelled reservation {res.reservation_code} and issued refund",
            user_id=actor_user_id,
            username=actor,
        )
        db.session.commit()
        return res

    def list_reservations(
        self,
        user_id: Optional[int] = None,
        status: str = "",
        search: str = "",
    ) -> List[Reservation]:
        """List reservations with optional user/status/search filtering."""
        query = Reservation.query
        if user_id is not None:
            query = query.filter(Reservation.user_id == user_id)
        if status:
            query = query.filter(Reservation.reservation_status == status.strip().upper())
        if search:
            term = f"%{search.strip()}%"
            query = query.join(Vehicle).filter(
                db.or_(
                    Reservation.reservation_code.ilike(term),
                    Vehicle.registration_number.ilike(term),
                )
            )
        return query.order_by(Reservation.created_at.desc()).all()
