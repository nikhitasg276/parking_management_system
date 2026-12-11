"""Pandas/NumPy analytics engine and CSV/PDF report generation tests."""

from datetime import datetime, timedelta
from services.parking_analytics import ParkingAnalyticsEngine
from services.report_generator import ReportGenerator
from services.transaction_processor import TransactionProcessor


def test_analytics_and_report_exports(app_instance):
    """Verify statistical calculations and CSV/PDF file creation from real DB records."""
    with app_instance.app_context():
        tx = TransactionProcessor()
        entry_dt = datetime.now() - timedelta(hours=3)
        rec = tx.process_vehicle_entry(
            registration_number="KA03EV1234",
            owner_name="EV Driver",
            owner_contact="9123456789",
            vehicle_category="ELECTRIC_VEHICLE",
            entry_time=entry_dt,
            actor="admin",
        )
        tx.process_vehicle_exit(rec.ticket_id, payment_method="CARD", pay_now=True, actor="admin")

        analytics = ParkingAnalyticsEngine().get_full_analytics()
        assert analytics["summary"]["total_vehicles_parked"] == 1
        assert analytics["summary"]["avg_duration_minutes"] >= 179
        assert analytics["summary"]["total_revenue"] > 0

        rg = ReportGenerator(reports_dir=app_instance.config["GENERATED_REPORTS_DIR"])
        csv_path = rg.generate_report("daily", "csv", actor="admin")
        pdf_path = rg.generate_report("revenue", "pdf", actor="admin")
        assert csv_path.exists() and csv_path.stat().st_size > 0
        assert pdf_path.exists() and pdf_path.stat().st_size > 0
