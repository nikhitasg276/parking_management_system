"""Test suite configuration and fixtures."""

import pytest
from app import create_app
from config import TestConfig
from models.parking_slot import ParkingSlot
from models.user import User
from utils.database import db


@pytest.fixture
def app_instance(tmp_path):
    """Create a fresh isolated Flask app with in-memory SQLite for each test."""
    class LocalTestConfig(TestConfig):
        GENERATED_REPORTS_DIR = tmp_path / "reports"
        DATASETS_DIR = tmp_path / "datasets"
        LOG_DIR = tmp_path / "logs"

    app = create_app(LocalTestConfig)
    with app.app_context():
        admin = User(
            full_name="Test Admin",
            username="admin",
            email="admin@test.local",
            phone="9999999999",
            role="ADMIN",
        )
        admin.set_password("admin123")

        driver = User(
            full_name="Test Driver",
            username="driver",
            email="driver@test.local",
            phone="8888888888",
            role="USER",
        )
        driver.set_password("user123")

        slots = [
            ParkingSlot(slot_number="A101", parking_floor="F1", parking_zone="Zone A", slot_type="COMPACT", vehicle_category="TWO_WHEELER", hourly_rate=20.0),
            ParkingSlot(slot_number="B101", parking_floor="F1", parking_zone="Zone B", slot_type="STANDARD", vehicle_category="FOUR_WHEELER", hourly_rate=40.0),
            ParkingSlot(slot_number="E201", parking_floor="F2", parking_zone="Zone EV", slot_type="EV_CHARGING", vehicle_category="ELECTRIC_VEHICLE", hourly_rate=30.0),
            ParkingSlot(slot_number="P301", parking_floor="F3", parking_zone="Zone VIP", slot_type="VIP_PREMIUM", vehicle_category="PREMIUM", hourly_rate=60.0),
        ]
        db.session.add_all([admin, driver, *slots])
        db.session.commit()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(app_instance):
    """Flask test client."""
    return app_instance.test_client()
