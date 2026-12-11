"""Data preprocessing and validation pipeline using Pandas and NumPy."""

from typing import Dict, List
import numpy as np
import pandas as pd
from models.parking_record import ParkingRecord
from models.parking_slot import ParkingSlot
from models.payment import Payment
from models.reservation import Reservation
from services.base_service import BaseService


class DataPreprocessor(BaseService):
    """Transforms SQLAlchemy records into clean Pandas DataFrames for analytics and reports."""

    def parking_records_dataframe(self, records: List[ParkingRecord]) -> pd.DataFrame:
        """Convert ParkingRecord ORM objects into a clean Pandas DataFrame."""
        if not records:
            return pd.DataFrame(
                columns=[
                    "record_id",
                    "ticket_id",
                    "registration_number",
                    "vehicle_type",
                    "slot_number",
                    "parking_floor",
                    "parking_zone",
                    "entry_time",
                    "exit_time",
                    "duration_minutes",
                    "duration_hours",
                    "final_fee",
                    "record_status",
                    "entry_hour",
                    "entry_date",
                ]
            )

        rows = [
            {
                "record_id": r.id,
                "ticket_id": r.ticket_id,
                "registration_number": r.vehicle.registration_number if r.vehicle else "UNKNOWN",
                "vehicle_type": r.vehicle.vehicle_type if r.vehicle else "FOUR_WHEELER",
                "slot_number": r.slot.slot_number if r.slot else "N/A",
                "parking_floor": r.slot.parking_floor if r.slot else "N/A",
                "parking_zone": r.slot.parking_zone if r.slot else "N/A",
                "entry_time": r.entry_time,
                "exit_time": r.exit_time,
                "duration_minutes": float(r.duration_minutes) if r.duration_minutes is not None else np.nan,
                "final_fee": float(r.final_fee or 0.0),
                "record_status": r.record_status,
            }
            for r in records
        ]
        df = pd.DataFrame(rows)
        df["entry_time"] = pd.to_datetime(df["entry_time"])
        df["exit_time"] = pd.to_datetime(df["exit_time"], errors="coerce")
        df["duration_minutes"] = pd.to_numeric(df["duration_minutes"], errors="coerce")
        df["duration_hours"] = np.round(df["duration_minutes"] / 60.0, 2)
        df["entry_hour"] = df["entry_time"].dt.hour
        df["entry_date"] = df["entry_time"].dt.strftime("%Y-%m-%d")
        df["entry_month"] = df["entry_time"].dt.strftime("%Y-%m")
        return df

    def payments_dataframe(self, payments: List[Payment]) -> pd.DataFrame:
        """Convert Payment ORM objects into a clean Pandas DataFrame."""
        if not payments:
            return pd.DataFrame(
                columns=[
                    "payment_reference",
                    "vehicle_registration",
                    "ticket_id",
                    "slot_number",
                    "total_amount",
                    "discount_amount",
                    "payment_method",
                    "payment_status",
                    "payment_date",
                    "payment_day",
                    "payment_month",
                ]
            )
        rows = [
            {
                "payment_reference": p.payment_reference,
                "vehicle_registration": p.vehicle_registration,
                "ticket_id": p.ticket_id or "RESERVATION",
                "slot_number": p.slot_number or "-",
                "total_amount": float(p.total_amount or 0.0),
                "discount_amount": float(p.discount_amount or 0.0),
                "payment_method": p.payment_method,
                "payment_status": p.payment_status,
                "payment_date": p.payment_date,
            }
            for p in payments
        ]
        df = pd.DataFrame(rows)
        df["payment_date"] = pd.to_datetime(df["payment_date"])
        df["payment_day"] = df["payment_date"].dt.strftime("%Y-%m-%d")
        df["payment_month"] = df["payment_date"].dt.strftime("%Y-%m")
        return df

    def slots_dataframe(self, slots: List[ParkingSlot]) -> pd.DataFrame:
        """Convert ParkingSlot ORM objects into a DataFrame."""
        if not slots:
            return pd.DataFrame(
                columns=[
                    "slot_number",
                    "parking_floor",
                    "parking_zone",
                    "vehicle_category",
                    "slot_status",
                    "hourly_rate",
                ]
            )
        rows = [
            {
                "slot_number": s.slot_number,
                "parking_floor": s.parking_floor,
                "parking_zone": s.parking_zone,
                "vehicle_category": s.vehicle_category,
                "slot_status": s.slot_status,
                "hourly_rate": float(s.hourly_rate),
            }
            for s in slots
        ]
        return pd.DataFrame(rows)

    def reservations_dataframe(self, reservations: List[Reservation]) -> pd.DataFrame:
        """Convert Reservation ORM objects into a DataFrame."""
        if not reservations:
            return pd.DataFrame(
                columns=[
                    "reservation_code",
                    "registration_number",
                    "slot_number",
                    "reservation_date",
                    "reservation_status",
                    "booking_amount",
                    "payment_status",
                ]
            )
        rows = [
            {
                "reservation_code": res.reservation_code,
                "registration_number": res.vehicle.registration_number if res.vehicle else "-",
                "slot_number": res.slot.slot_number if res.slot else "-",
                "reservation_date": res.reservation_date.strftime("%Y-%m-%d"),
                "reservation_status": res.reservation_status,
                "booking_amount": float(res.booking_amount or 0.0),
                "payment_status": res.payment_status,
            }
            for res in reservations
        ]
        return pd.DataFrame(rows)

    @staticmethod
    def summarize_numeric_series(values: pd.Series) -> Dict[str, float]:
        """Compute clean statistical summary using NumPy with empty-safe guards."""
        clean = values.dropna().to_numpy(dtype=float)
        if clean.size == 0:
            return {"mean": 0.0, "median": 0.0, "min": 0.0, "max": 0.0, "std": 0.0}
        return {
            "mean": round(float(np.mean(clean)), 2),
            "median": round(float(np.median(clean)), 2),
            "min": round(float(np.min(clean)), 2),
            "max": round(float(np.max(clean)), 2),
            "std": round(float(np.std(clean)), 2),
        }
