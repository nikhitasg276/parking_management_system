"""Rule-based ParkingFeeCalculator boundary, daily max, and discount tests."""

from datetime import datetime
from services.parking_fee_calculator import ParkingFeeCalculator


def test_exact_hourly_boundary_and_pricing_rules():
    """Verify 60m is billed as 1 hour, 61m as 2 hours, plus discounts and daily caps."""
    calc = ParkingFeeCalculator(late_night_start=23, late_night_end=5)

    entry = datetime(2026, 12, 10, 10, 0, 0)
    exact_1h = datetime(2026, 12, 10, 11, 0, 0)
    over_1h = datetime(2026, 12, 10, 11, 1, 0)

    b1 = calc.calculate_fee("FOUR_WHEELER", entry, exact_1h)
    assert b1.billable_hours == 1
    assert b1.final_amount == 40.0

    b2 = calc.calculate_fee("FOUR_WHEELER", entry, over_1h)
    assert b2.billable_hours == 2
    assert b2.final_amount == 60.0  # 40 + 20

    # Two-wheeler 10% discount
    b3 = calc.calculate_fee("TWO_WHEELER", entry, over_1h, discount_code="MEMBER_10")
    assert b3.subtotal == 30.0  # 20 + 10
    assert b3.discount_amount == 3.0
    assert b3.final_amount == 27.0

    # Daily max cap check (15 hours FOUR_WHEELER = 40 + 14*20 = 320 -> capped at 300)
    long_exit = datetime(2026, 12, 11, 1, 0, 0)
    b4 = calc.calculate_fee("FOUR_WHEELER", entry, long_exit)
    assert b4.daily_max_applied is True
    assert b4.subtotal == 300.0
