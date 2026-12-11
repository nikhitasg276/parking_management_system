"""Reservation overlap prevention and cancellation tests."""

import pytest
from datetime import datetime, timedelta
from models.user import User
from services.reservation_manager import ReservationManager
from services.vehicle_manager import VehicleManager
from utils.validators import DomainRuleError


def test_prevent_overlapping_reservations_and_cancel(app_instance):
    """Ensure two overlapping reservations on the same slot are rejected and cancellation refunds."""
    with app_instance.app_context():
        user = User.query.filter_by(username="driver").first()
        vm = VehicleManager()
        v1 = vm.add_vehicle("KA02AA1111", "Driver One", "9876543210", "FOUR_WHEELER", account_id=user.id)
        v2 = vm.add_vehicle("KA02BB2222", "Driver Two", "9876543211", "FOUR_WHEELER", account_id=user.id)

        rm = ReservationManager()
        tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")

        res1 = rm.create_reservation(
            user_id=user.id,
            vehicle_id=v1.id,
            res_date_str=tomorrow,
            start_time_str="10:00",
            end_time_str="13:00",
            vehicle_category="FOUR_WHEELER",
            actor=user.username,
        )
        assert res1.reservation_status == "CONFIRMED"

        # Overlapping time window on exact same slot must fail
        with pytest.raises(DomainRuleError):
            rm.create_reservation(
                user_id=user.id,
                vehicle_id=v2.id,
                res_date_str=tomorrow,
                start_time_str="11:30",
                end_time_str="14:00",
                vehicle_category="FOUR_WHEELER",
                slot_id=res1.slot_id,
                actor=user.username,
            )

        # Cancel refunds payment
        cancelled = rm.cancel_reservation(res1.id, actor_user_id=user.id, is_admin=False, actor=user.username)
        assert cancelled.reservation_status == "CANCELLED"
        assert cancelled.payment_status == "REFUNDED"
