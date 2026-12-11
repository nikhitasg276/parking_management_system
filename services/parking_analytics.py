"""ParkingAnalyticsEngine: Pure statistical analysis using Pandas and NumPy (zero ML/AI)."""

from datetime import datetime, timedelta
from typing import Dict, List
import numpy as np
import pandas as pd
from config import Config
from models.parking_record import ParkingRecord
from models.parking_slot import ParkingSlot
from models.payment import Payment
from models.reservation import Reservation
from services.base_service import BaseService
from services.data_preprocessor import DataPreprocessor


class ParkingAnalyticsEngine(BaseService):
    """Computes rule-based statistical metrics, peak hours, utilization, and trends."""

    def __init__(self, preprocessor: DataPreprocessor | None = None):
        super().__init__()
        self._preprocessor = preprocessor or DataPreprocessor()

    def get_dashboard_metrics(self) -> Dict[str, object]:
        """Compute live dashboard KPIs and Chart.js datasets directly from SQLite records."""
        now = datetime.now()
        today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

        slots = ParkingSlot.query.all()
        total_slots = len(slots)
        available_slots = sum(1 for s in slots if s.slot_status == "AVAILABLE")
        occupied_slots = sum(1 for s in slots if s.slot_status == "OCCUPIED")
        reserved_slots = sum(1 for s in slots if s.slot_status == "RESERVED")
        maintenance_slots = sum(1 for s in slots if s.slot_status == "MAINTENANCE")
        occupancy_pct = round((occupied_slots / total_slots) * 100.0, 1) if total_slots else 0.0

        records = ParkingRecord.query.all()
        payments = Payment.query.all()

        entered_today = sum(1 for r in records if r.entry_time >= today_start)
        exited_today = sum(
            1 for r in records if r.exit_time is not None and r.exit_time >= today_start
        )
        currently_parked = sum(1 for r in records if r.record_status == "ACTIVE")

        revenue_today = round(
            sum(
                p.total_amount
                for p in payments
                if p.payment_status == "PAID" and p.payment_date >= today_start
            ),
            2,
        )
        revenue_month = round(
            sum(
                p.total_amount
                for p in payments
                if p.payment_status == "PAID" and p.payment_date >= month_start
            ),
            2,
        )
        pending_payments_sum = round(
            sum(p.total_amount for p in payments if p.payment_status == "PENDING"),
            2,
        )
        pending_payments_count = sum(1 for p in payments if p.payment_status == "PENDING")

        # Category distribution across slots
        category_counts = {
            cat: sum(1 for s in slots if s.vehicle_category == cat)
            for cat in Config.VEHICLE_CATEGORIES
        }

        # Last 7 days entry & exit + daily revenue trends
        records_df = self._preprocessor.parking_records_dataframe(records)
        payments_df = self._preprocessor.payments_dataframe(payments)

        last_7_days = [(today_start - timedelta(days=i)).strftime("%Y-%m-%d") for i in range(6, -1, -1)]
        daily_entries = []
        daily_exits = []
        daily_revenue = []

        for day_str in last_7_days:
            if not records_df.empty:
                entries_c = int((records_df["entry_date"] == day_str).sum())
                exits_c = int(
                    (
                        records_df["exit_time"].notna()
                        & (records_df["exit_time"].dt.strftime("%Y-%m-%d") == day_str)
                    ).sum()
                )
            else:
                entries_c = 0
                exits_c = 0
            daily_entries.append(entries_c)
            daily_exits.append(exits_c)

            if not payments_df.empty:
                rev_c = float(
                    payments_df[
                        (payments_df["payment_status"] == "PAID")
                        & (payments_df["payment_day"] == day_str)
                    ]["total_amount"].sum()
                )
            else:
                rev_c = 0.0
            daily_revenue.append(round(rev_c, 2))

        # Hourly occupancy profile (0..23) based on historical entries
        hourly_labels = [f"{h:02d}:00" for h in range(24)]
        if not records_df.empty:
            hour_counts = records_df["entry_hour"].value_counts().to_dict()
            hourly_values = [int(hour_counts.get(h, 0)) for h in range(24)]
        else:
            hourly_values = [0] * 24

        # Monthly revenue trend (last 6 months)
        if not payments_df.empty:
            paid_df = payments_df[payments_df["payment_status"] == "PAID"]
            monthly_series = paid_df.groupby("payment_month")["total_amount"].sum().sort_index()
            monthly_labels = list(monthly_series.index[-6:])
            monthly_values = [round(float(monthly_series[m]), 2) for m in monthly_labels]
        else:
            monthly_labels = [now.strftime("%Y-%m")]
            monthly_values = [0.0]

        return {
            "kpis": {
                "total_slots": total_slots,
                "available_slots": available_slots,
                "occupied_slots": occupied_slots,
                "reserved_slots": reserved_slots,
                "maintenance_slots": maintenance_slots,
                "currently_parked": currently_parked,
                "entered_today": entered_today,
                "exited_today": exited_today,
                "revenue_today": revenue_today,
                "revenue_month": revenue_month,
                "pending_payments_amount": pending_payments_sum,
                "pending_payments_count": pending_payments_count,
                "occupancy_percentage": occupancy_pct,
            },
            "charts": {
                "slot_status": {
                    "labels": ["Available", "Occupied", "Reserved", "Maintenance"],
                    "values": [available_slots, occupied_slots, reserved_slots, maintenance_slots],
                },
                "category_distribution": {
                    "labels": [c.replace("_", " ").title() for c in Config.VEHICLE_CATEGORIES],
                    "values": [category_counts[c] for c in Config.VEHICLE_CATEGORIES],
                },
                "daily_traffic": {
                    "labels": [d[5:] for d in last_7_days],
                    "entries": daily_entries,
                    "exits": daily_exits,
                },
                "daily_revenue": {
                    "labels": [d[5:] for d in last_7_days],
                    "values": daily_revenue,
                },
                "monthly_revenue": {
                    "labels": monthly_labels,
                    "values": monthly_values,
                },
                "hourly_occupancy": {
                    "labels": hourly_labels,
                    "values": hourly_values,
                },
            },
        }

    def get_full_analytics(self, start_date: str = "", end_date: str = "") -> Dict[str, object]:
        """Compute detailed Pandas + NumPy statistical analytics across historical records."""
        records_query = ParkingRecord.query
        payments_query = Payment.query
        reservations_query = Reservation.query

        if start_date:
            s_dt = datetime.strptime(start_date, "%Y-%m-%d")
            records_query = records_query.filter(ParkingRecord.entry_time >= s_dt)
            payments_query = payments_query.filter(Payment.payment_date >= s_dt)
            reservations_query = reservations_query.filter(Reservation.reservation_date >= s_dt.date())
        if end_date:
            e_dt = datetime.strptime(end_date, "%Y-%m-%d") + timedelta(days=1)
            records_query = records_query.filter(ParkingRecord.entry_time < e_dt)
            payments_query = payments_query.filter(Payment.payment_date < e_dt)
            reservations_query = reservations_query.filter(Reservation.reservation_date < e_dt.date())

        records = records_query.all()
        payments = payments_query.all()
        reservations = reservations_query.all()
        slots = ParkingSlot.query.all()

        records_df = self._preprocessor.parking_records_dataframe(records)
        payments_df = self._preprocessor.payments_dataframe(payments)
        res_df = self._preprocessor.reservations_dataframe(reservations)
        slots_df = self._preprocessor.slots_dataframe(slots)

        duration_stats = self._preprocessor.summarize_numeric_series(
            records_df["duration_minutes"]
        )

        total_vehicles_parked = int(len(records_df))
        total_slots = max(1, len(slots))
        occupied_now = sum(1 for s in slots if s.slot_status == "OCCUPIED")
        occupancy_pct = round((occupied_now / total_slots) * 100.0, 1)

        # Peak hours via deterministic histogram / groupby
        if not records_df.empty:
            hour_counts = records_df.groupby("entry_hour").size()
            peak_hour = int(hour_counts.idxmax())
            peak_hour_label = f"{peak_hour:02d}:00 - {(peak_hour + 1) % 24:02d}:00"
            avg_hourly_occupancy = round(float(np.mean(hour_counts.to_numpy())), 2)
            hourly_dist = {f"{h:02d}:00": int(hour_counts.get(h, 0)) for h in range(24)}
        else:
            peak_hour_label = "N/A"
            avg_hourly_occupancy = 0.0
            hourly_dist = {f"{h:02d}:00": 0 for h in range(24)}

        # Daily and monthly counts
        today_str = datetime.now().strftime("%Y-%m-%d")
        month_str = datetime.now().strftime("%Y-%m")
        if not records_df.empty:
            daily_vehicle_count = int((records_df["entry_date"] == today_str).sum())
            monthly_vehicle_count = int((records_df["entry_month"] == month_str).sum())
        else:
            daily_vehicle_count = 0
            monthly_vehicle_count = 0

        # Revenue stats
        if not payments_df.empty:
            paid_df = payments_df[payments_df["payment_status"] == "PAID"]
            total_revenue = round(float(paid_df["total_amount"].sum()), 2)
            avg_rev_per_vehicle = (
                round(float(total_revenue / max(1, total_vehicles_parked)), 2)
                if total_vehicles_parked
                else 0.0
            )
            payment_status_counts = payments_df["payment_status"].value_counts().to_dict()
            payment_method_totals = (
                paid_df.groupby("payment_method")["total_amount"].sum().round(2).to_dict()
            )
            daily_rev_series = paid_df.groupby("payment_day")["total_amount"].sum().sort_index()
            daily_rev_labels = list(daily_rev_series.index[-14:])
            daily_rev_values = [round(float(daily_rev_series[d]), 2) for d in daily_rev_labels]
        else:
            total_revenue = 0.0
            avg_rev_per_vehicle = 0.0
            payment_status_counts = {}
            payment_method_totals = {}
            daily_rev_labels = []
            daily_rev_values = []

        # Slot, zone, floor utilization
        if not records_df.empty:
            top_slots_series = records_df["slot_number"].value_counts().head(8)
            top_slots = [
                {"slot_number": k, "uses": int(v)} for k, v in top_slots_series.items()
            ]
            zone_usage = records_df["parking_zone"].value_counts().to_dict()
            floor_usage = records_df["parking_floor"].value_counts().to_dict()
            category_dist = records_df["vehicle_type"].value_counts().to_dict()
            unique_slots_used = int(records_df["slot_number"].nunique())
            slot_utilization_pct = round((unique_slots_used / total_slots) * 100.0, 1)
        else:
            top_slots = []
            zone_usage = {}
            floor_usage = {}
            category_dist = {}
            slot_utilization_pct = 0.0

        # Floor comparison including slot capacity
        floor_comparison = []
        if not slots_df.empty:
            for floor_name, grp in slots_df.groupby("parking_floor"):
                uses = int(floor_usage.get(floor_name, 0))
                cap = int(len(grp))
                floor_comparison.append(
                    {
                        "floor": floor_name,
                        "total_slots": cap,
                        "occupied_now": int((grp["slot_status"] == "OCCUPIED").sum()),
                        "historical_sessions": uses,
                    }
                )

        # Reservation stats
        if not res_df.empty:
            res_status_counts = res_df["reservation_status"].value_counts().to_dict()
        else:
            res_status_counts = {}

        return {
            "summary": {
                "total_vehicles_parked": total_vehicles_parked,
                "avg_duration_minutes": duration_stats["mean"],
                "median_duration_minutes": duration_stats["median"],
                "max_duration_minutes": duration_stats["max"],
                "min_duration_minutes": duration_stats["min"],
                "std_duration_minutes": duration_stats["std"],
                "avg_hourly_occupancy": avg_hourly_occupancy,
                "peak_parking_hour": peak_hour_label,
                "daily_vehicle_count": daily_vehicle_count,
                "monthly_vehicle_count": monthly_vehicle_count,
                "occupancy_percentage": occupancy_pct,
                "slot_utilization_percentage": slot_utilization_pct,
                "total_revenue": total_revenue,
                "avg_revenue_per_vehicle": avg_rev_per_vehicle,
            },
            "top_slots": top_slots,
            "zone_usage": zone_usage,
            "floor_usage": floor_usage,
            "floor_comparison": floor_comparison,
            "category_distribution": category_dist,
            "hourly_distribution": hourly_dist,
            "daily_revenue": {"labels": daily_rev_labels, "values": daily_rev_values},
            "reservation_stats": {
                "total": len(reservations),
                "by_status": res_status_counts,
            },
            "payment_stats": {
                "total": len(payments),
                "by_status": payment_status_counts,
                "by_method": payment_method_totals,
            },
        }
