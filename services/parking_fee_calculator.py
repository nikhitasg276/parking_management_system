"""Rule-based Parking Fee Calculation Engine using OOP polymorphism."""

import json
import math
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, Optional
from config import Config
from models.system_setting import SystemSetting
from services.base_service import BaseService


@dataclass
class FeeBreakdown:
    """Structured fee breakdown returned by ParkingFeeCalculator."""

    vehicle_category: str
    entry_time: datetime
    exit_time: datetime
    duration_minutes: int
    billable_hours: int
    duration_display: str
    first_hour_rate: float
    additional_hour_rate: float
    initial_charge: float
    additional_hours_charge: float
    late_night_charge: float
    subtotal: float
    daily_max_applied: bool
    discount_code: str
    discount_amount: float
    final_amount: float

    def to_dict(self) -> dict:
        return {
            "vehicle_category": self.vehicle_category,
            "entry_time": self.entry_time.strftime("%Y-%m-%d %H:%M"),
            "exit_time": self.exit_time.strftime("%Y-%m-%d %H:%M"),
            "duration_minutes": self.duration_minutes,
            "billable_hours": self.billable_hours,
            "duration_display": self.duration_display,
            "first_hour_rate": self.first_hour_rate,
            "additional_hour_rate": self.additional_hour_rate,
            "initial_charge": round(self.initial_charge, 2),
            "additional_hours_charge": round(self.additional_hours_charge, 2),
            "late_night_charge": round(self.late_night_charge, 2),
            "subtotal": round(self.subtotal, 2),
            "daily_max_applied": self.daily_max_applied,
            "discount_code": self.discount_code,
            "discount_amount": round(self.discount_amount, 2),
            "final_amount": round(self.final_amount, 2),
        }


class BasePricingStrategy(ABC):
    """Abstract base class demonstrating polymorphism for category pricing rules."""

    def __init__(
        self,
        first_hour: float,
        additional_hour: float,
        daily_max: float,
        late_night_surcharge: float,
    ):
        self._first_hour = float(first_hour)
        self._additional_hour = float(additional_hour)
        self._daily_max = float(daily_max)
        self._late_night_surcharge = float(late_night_surcharge)

    @property
    def first_hour(self) -> float:
        return self._first_hour

    @property
    def additional_hour(self) -> float:
        return self._additional_hour

    @abstractmethod
    def compute_base_and_extra(self, billable_hours: int) -> tuple[float, float]:
        """Return (initial_charge, additional_hours_charge)."""

    def apply_daily_cap(self, total_days: int, amount: float) -> tuple[float, bool]:
        """Cap charges per 24-hour cycle using configured daily maximum."""
        cap = self._daily_max * max(1, total_days)
        if amount > cap:
            return round(cap, 2), True
        return round(amount, 2), False


class StandardCategoryPricing(BasePricingStrategy):
    """Standard first-hour + incremental hourly pricing rule."""

    def compute_base_and_extra(self, billable_hours: int) -> tuple[float, float]:
        if billable_hours <= 1:
            return self._first_hour, 0.0
        extra_hours = billable_hours - 1
        return self._first_hour, round(extra_hours * self._additional_hour, 2)


class PremiumCategoryPricing(BasePricingStrategy):
    """Premium/VIP bay pricing strategy."""

    def compute_base_and_extra(self, billable_hours: int) -> tuple[float, float]:
        if billable_hours <= 1:
            return self._first_hour, 0.0
        extra_hours = billable_hours - 1
        return self._first_hour, round(extra_hours * self._additional_hour, 2)


class ParkingFeeCalculator(BaseService):
    """Calculates parking duration, charges, surcharges, caps, and discounts."""

    def __init__(
        self,
        pricing_rules: Optional[Dict[str, Dict[str, float]]] = None,
        discount_rules: Optional[Dict[str, float]] = None,
        late_night_start: int = Config.LATE_NIGHT_START_HOUR,
        late_night_end: int = Config.LATE_NIGHT_END_HOUR,
    ):
        super().__init__()
        self._pricing_rules = pricing_rules or self._load_pricing_rules()
        self._discount_rules = discount_rules or dict(Config.DEFAULT_DISCOUNT_RULES)
        self._late_night_start = late_night_start
        self._late_night_end = late_night_end

    def _load_pricing_rules(self) -> Dict[str, Dict[str, float]]:
        """Load configurable rules from database if initialized, else defaults."""
        rules = {k: dict(v) for k, v in Config.DEFAULT_PRICING_RULES.items()}
        try:
            setting = SystemSetting.query.filter_by(setting_key="pricing_rules").first()
            if setting:
                stored = json.loads(setting.setting_value)
                for cat, vals in stored.items():
                    if cat in rules:
                        rules[cat].update({k: float(v) for k, v in vals.items()})
        except Exception:
            pass
        return rules

    def get_strategy(self, vehicle_category: str) -> BasePricingStrategy:
        """Factory method returning the polymorphic strategy for a vehicle category."""
        cat = (vehicle_category or "FOUR_WHEELER").upper()
        cfg = self._pricing_rules.get(cat, self._pricing_rules["FOUR_WHEELER"])
        if cat == "PREMIUM":
            return PremiumCategoryPricing(**cfg)
        return StandardCategoryPricing(**cfg)

    @staticmethod
    def calculate_duration(entry_time: datetime, exit_time: datetime) -> tuple[int, int, str]:
        """
        Compute exact duration in minutes and billable hours.
        Avoids overcharging on exact hourly boundaries (e.g., 60m -> 1h, 61m -> 2h).
        """
        if exit_time < entry_time:
            raise ValueError("Exit time cannot be earlier than entry time.")
        total_seconds = int((exit_time - entry_time).total_seconds())
        duration_minutes = max(1, math.ceil(total_seconds / 60)) if total_seconds > 0 else 1
        billable_hours = max(1, math.ceil(total_seconds / 3600)) if total_seconds > 0 else 1

        hours, mins = divmod(duration_minutes, 60)
        if hours and mins:
            display = f"{hours}h {mins}m"
        elif hours:
            display = f"{hours}h 0m"
        else:
            display = f"{mins}m"
        return duration_minutes, billable_hours, display

    def is_late_night_applicable(self, entry_time: datetime, exit_time: datetime) -> bool:
        """Check whether the parking session overlaps configured late-night hours."""
        # Check setting override if present
        try:
            setting = SystemSetting.query.filter_by(setting_key="late_night_enabled").first()
            if setting and setting.setting_value.lower() == "false":
                return False
        except Exception:
            pass

        def in_late_window(hour: int) -> bool:
            if self._late_night_start > self._late_night_end:
                return hour >= self._late_night_start or hour < self._late_night_end
            return self._late_night_start <= hour < self._late_night_end

        return in_late_window(entry_time.hour) or in_late_window(exit_time.hour)

    def calculate_fee(
        self,
        vehicle_category: str,
        entry_time: datetime,
        exit_time: Optional[datetime] = None,
        discount_code: str = "NONE",
        slot_hourly_override: Optional[float] = None,
    ) -> FeeBreakdown:
        """Calculate complete rule-based parking fee breakdown."""
        exit_dt = exit_time or datetime.now()
        duration_minutes, billable_hours, duration_display = self.calculate_duration(
            entry_time, exit_dt
        )
        strategy = self.get_strategy(vehicle_category)

        # Respect slot-specific base rate if higher/customized
        if slot_hourly_override and slot_hourly_override > 0:
            first_rate = float(slot_hourly_override)
            extra_rate = round(first_rate * 0.5, 2)
            strategy = StandardCategoryPricing(
                first_hour=first_rate,
                additional_hour=extra_rate,
                daily_max=strategy._daily_max,
                late_night_surcharge=strategy._late_night_surcharge,
            )

        initial_charge, additional_charge = strategy.compute_base_and_extra(billable_hours)
        late_night_charge = (
            strategy._late_night_surcharge
            if self.is_late_night_applicable(entry_time, exit_dt)
            else 0.0
        )

        raw_subtotal = initial_charge + additional_charge + late_night_charge
        total_days = max(1, math.ceil(billable_hours / 24))
        capped_subtotal, daily_max_applied = strategy.apply_daily_cap(total_days, raw_subtotal)

        code = (discount_code or "NONE").upper()
        discount_pct = self._discount_rules.get(code, 0.0)
        discount_amount = round(capped_subtotal * (discount_pct / 100.0), 2)
        final_amount = round(max(0.0, capped_subtotal - discount_amount), 2)

        return FeeBreakdown(
            vehicle_category=vehicle_category.upper(),
            entry_time=entry_time,
            exit_time=exit_dt,
            duration_minutes=duration_minutes,
            billable_hours=billable_hours,
            duration_display=duration_display,
            first_hour_rate=strategy.first_hour,
            additional_hour_rate=strategy.additional_hour,
            initial_charge=initial_charge,
            additional_hours_charge=additional_charge,
            late_night_charge=late_night_charge,
            subtotal=capped_subtotal,
            daily_max_applied=daily_max_applied,
            discount_code=code,
            discount_amount=discount_amount,
            final_amount=final_amount,
        )
