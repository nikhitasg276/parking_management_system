"""Parking slot allocation, duplicate entry prevention, and exit release tests."""

import pytest
from datetime import datetime, timedelta
from models.parking_slot import ParkingSlot
from services.transaction_processor import TransactionProcessor
from utils.validators import DomainRuleError


def test_entry_exit_and_no_double_allocation(app_instance):
    """Verify entry allocates compatible slot, blocks duplicate entry, and exit releases slot."""
    with app_instance.app_context():
        tx = TransactionProcessor()
        entry_dt = datetime.now() - timedelta(hours=2)

        rec = tx.process_vehicle_entry(
            registration_number="KA01XY9999",
            owner_name="Test Owner",
            owner_contact="9876543210",
            vehicle_category="FOUR_WHEELER",
            entry_time=entry_dt,
            actor="admin",
        )
        assert rec.slot.slot_number == "B101"
        assert rec.slot.slot_status == "OCCUPIED"

        # Duplicate entry for same vehicle must fail
        with pytest.raises(DomainRuleError):
            tx.process_vehicle_entry(
                registration_number="KA01XY9999",
                owner_name="Test Owner",
                owner_contact="9876543210",
                vehicle_category="FOUR_WHEELER",
                actor="admin",
            )

        # Second four-wheeler when B101 is the only FOUR_WHEELER slot must raise no-slot error
        with pytest.raises(DomainRuleError):
            tx.process_vehicle_entry(
                registration_number="KA01XY8888",
                owner_name="Another Owner",
                owner_contact="9876543211",
                vehicle_category="FOUR_WHEELER",
                actor="admin",
            )

        # Exit frees the slot
        result = tx.process_vehicle_exit(rec.ticket_id, payment_method="UPI", pay_now=True, actor="admin")
        assert result["record"]["record_status"] == "COMPLETED"
        slot = ParkingSlot.query.filter_by(slot_number="B101").first()
        assert slot.slot_status == "AVAILABLE"
        assert slot.current_vehicle_id is None


def test_csv_vehicle_import_validation(client):
    """Verify CSV vehicle upload rejects invalid extensions and imports valid CSV rows."""
    import io

    client.post("/login", data={"username": "admin", "password": "admin123"})

    # Reject non-CSV upload
    bad_resp = client.post(
        "/vehicles/import-csv",
        data={"csv_file": (io.BytesIO(b"not a csv"), "test.txt")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert b"Only .csv files are permitted" in bad_resp.data

    # Accept valid CSV upload
    csv_bytes = (
        b"registration_number,owner_name,owner_contact,vehicle_type,vehicle_model,vehicle_color\n"
        b"KA09ZZ1010,Bulk User,9876543210,FOUR_WHEELER,Honda Jazz,Blue\n"
    )
    good_resp = client.post(
        "/vehicles/import-csv",
        data={"csv_file": (io.BytesIO(csv_bytes), "vehicles.csv")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert good_resp.status_code == 200
    assert b"KA09ZZ1010" in good_resp.data
