"""Synthetic data seeding for demonstration, analytics, and sample dataset export."""

import csv
import json
import random
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from sqlalchemy.exc import IntegrityError
from config import Config
from models.parking_alert import ParkingAlert
from models.parking_record import ParkingRecord
from models.parking_slot import ParkingSlot
from models.payment import Payment
from models.reservation import Reservation
from models.system_setting import SystemSetting
from models.user import User
from models.vehicle import Vehicle
from services.parking_fee_calculator import ParkingFeeCalculator
from utils.database import db


def seed_initial_data(datasets_dir: Path = Config.DATASETS_DIR) -> None:
    """Populate database with realistic synthetic slots, users, vehicles, records, reservations, payments, and alerts."""
    datasets_dir.mkdir(parents=True, exist_ok=True)

    # 1. Seed Default Settings if empty
    if not SystemSetting.query.filter_by(setting_key="pricing_rules").first():
        db.session.add(
            SystemSetting(
                setting_key="pricing_rules",
                setting_value=json.dumps(Config.DEFAULT_PRICING_RULES),
                description="Category-wise rule-based parking fee configuration",
            )
        )
        db.session.add(
            SystemSetting(
                setting_key="late_night_enabled",
                setting_value="true",
                description="Apply late-night parking surcharge between 22:00 and 06:00",
            )
        )
        db.session.add(
            SystemSetting(
                setting_key="overstay_threshold_hours",
                setting_value=str(Config.OVERSTAY_THRESHOLD_HOURS),
                description="Hours before generating OVERSTAY_DURATION alert",
            )
        )
        db.session.commit()

    # 2. Ensure core Admin & Demo Users exist (idempotent even if a user registered first)
    demo_users = [
        ("System Administrator", "admin", "admin@smartpark.local", "9876543210", "ADMIN", "admin123"),
        ("Aarav Sharma", "aarav", "aarav@smartpark.local", "9811223344", "USER", "user123"),
        ("Priya Nair", "priya", "priya@smartpark.local", "9822334455", "USER", "user123"),
        ("Rohan Verma", "rohan", "rohan@smartpark.local", "9833445566", "USER", "user123"),
    ]
    created_any_user = False
    for full_name, uname, email, phone, role, raw_pw in demo_users:
        if not User.query.filter_by(username=uname).first():
            u = User(
                full_name=full_name,
                username=uname,
                email=email,
                phone=phone,
                role=role,
                is_active_account=True,
            )
            u.set_password(raw_pw)
            db.session.add(u)
            created_any_user = True
    if created_any_user:
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()

    if ParkingSlot.query.count() > 0:
        return

    # 3. Seed 32 Parking Slots across F1, F2, F3 and Zones A, B, C, EV, VIP
    slot_specs = [
        # Floor F1 - Zone A (Two-wheeler: 8 slots)
        *[("A10" + str(i), "F1", "Zone A", "COMPACT", "TWO_WHEELER", 20.0) for i in range(1, 9)],
        # Floor F1 - Zone B (Four-wheeler: 8 slots)
        *[("B10" + str(i), "F1", "Zone B", "STANDARD", "FOUR_WHEELER", 40.0) for i in range(1, 9)],
        # Floor F2 - Zone B (Four-wheeler: 6 slots)
        *[("B20" + str(i), "F2", "Zone B", "STANDARD", "FOUR_WHEELER", 40.0) for i in range(1, 7)],
        # Floor F2 - Zone EV (Electric vehicle: 4 slots)
        *[("E20" + str(i), "F2", "Zone EV", "EV_CHARGING", "ELECTRIC_VEHICLE", 30.0) for i in range(1, 5)],
        # Floor F3 - Zone VIP (Premium: 4 slots)
        *[("P30" + str(i), "F3", "Zone VIP", "VIP_PREMIUM", "PREMIUM", 60.0) for i in range(1, 5)],
        # Floor F1 - Zone C (Accessible: 2 slots)
        ("C101", "F1", "Zone C", "ACCESSIBLE", "ACCESSIBLE", 20.0),
        ("C102", "F1", "Zone C", "ACCESSIBLE", "ACCESSIBLE", 20.0),
    ]
    slots = []
    for num, flr, zone, s_type, cat, rate in slot_specs:
        slot = ParkingSlot(
            slot_number=num,
            parking_floor=flr,
            parking_zone=zone,
            slot_type=s_type,
            vehicle_category=cat,
            slot_status="AVAILABLE",
            hourly_rate=rate,
        )
        slots.append(slot)
    db.session.add_all(slots)
    db.session.commit()

    # 4. Seed 18 Synthetic Vehicles + write datasets/sample_vehicles.csv
    users = User.query.filter_by(role="USER").all()
    sample_vehicles = [
        ("KA01AB1234", "Aarav Sharma", "9811223344", "FOUR_WHEELER", "Hyundai Creta", "White", users[0].id),
        ("KA02CD5678", "Aarav Sharma", "9811223344", "TWO_WHEELER", "Honda Activa 6G", "Blue", users[0].id),
        ("KA03EF9012", "Priya Nair", "9822334455", "ELECTRIC_VEHICLE", "Tata Nexon EV", "Teal", users[1].id),
        ("KA04GH3456", "Priya Nair", "9822334455", "PREMIUM", "BMW 3 Series", "Black", users[1].id),
        ("KA05IJ7890", "Rohan Verma", "9833445566", "FOUR_WHEELER", "Maruti Swift", "Red", users[2].id),
        ("KA01KL2468", "Rohan Verma", "9833445566", "TWO_WHEELER", "Royal Enfield Classic", "Matte Black", users[2].id),
        ("KA05MN1357", "Sneha Kulkarni", "9844556677", "FOUR_WHEELER", "Kia Seltos", "Silver", None),
        ("KA03OP8642", "Vikram Rao", "9855667788", "ELECTRIC_VEHICLE", "MG ZS EV", "White", None),
        ("KA02QR9753", "Meera Iyer", "9866778899", "ACCESSIBLE", "Honda City", "Grey", None),
        ("KA04ST1122", "Karan Patel", "9877889900", "PREMIUM", "Audi A4", "Navy", None),
        ("KA01UV3344", "Divya Menon", "9888990011", "TWO_WHEELER", "TVS Jupiter", "Silver", None),
        ("KA05WX5566", "Aditya Joshi", "9899001122", "FOUR_WHEELER", "Toyota Innova", "Bronze", None),
        ("KA02YZ7788", "Neha Gupta", "9711223344", "TWO_WHEELER", "Yamaha FZ", "Blue", None),
        ("KA03AA9900", "Siddharth Roy", "9722334455", "ELECTRIC_VEHICLE", "Ather 450X", "Green", None),
        ("KA04BB1212", "Ananya Das", "9733445566", "FOUR_WHEELER", "VW Polo", "Red", None),
        ("KA01CC3434", "Manish Tiwari", "9744556677", "PREMIUM", "Mercedes C200", "White", None),
    ]
    vehicles = []
    for reg, owner, phone, cat, model, color, uid in sample_vehicles:
        v = Vehicle(
            registration_number=reg,
            owner_name=owner,
            owner_contact=phone,
            vehicle_type=cat,
            vehicle_model=model,
            vehicle_color=color,
            account_id=uid,
            vehicle_status="ACTIVE",
        )
        vehicles.append(v)
    db.session.add_all(vehicles)
    db.session.commit()

    csv_path = datasets_dir / "sample_vehicles.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["registration_number", "owner_name", "owner_contact", "vehicle_type", "vehicle_model", "vehicle_color"])
        for row in sample_vehicles:
            writer.writerow(row[:6])

    # 5. Seed Historical Completed Parking Records across the last 7 days for rich analytics & charts
    calc = ParkingFeeCalculator()
    rng = random.Random(42)
    now = datetime.now()
    methods = ["UPI", "CARD", "CASH", "ONLINE"]

    slots_by_cat = {
        cat: [s for s in slots if s.vehicle_category == cat]
        for cat in Config.VEHICLE_CATEGORIES
    }

    for days_ago in range(6, -1, -1):
        day_base = (now - timedelta(days=days_ago)).replace(hour=0, minute=0, second=0, microsecond=0)
        sessions_count = rng.randint(4, 7) if days_ago > 0 else 4
        for idx in range(sessions_count):
            veh = vehicles[(days_ago * 5 + idx) % len(vehicles)]
            slot = slots_by_cat[veh.vehicle_type][idx % len(slots_by_cat[veh.vehicle_type])]
            entry_hr = rng.choice([8, 9, 10, 11, 13, 15, 17, 18, 20])
            if days_ago == 0 and entry_hr >= now.hour:
                entry_hr = max(0, now.hour - 3)
            entry_dt = day_base + timedelta(hours=entry_hr, minutes=rng.randint(0, 45))
            dur_mins = rng.choice([45, 75, 110, 140, 195, 240, 310])
            exit_dt = min(now - timedelta(minutes=10), entry_dt + timedelta(minutes=dur_mins))
            if exit_dt <= entry_dt:
                exit_dt = entry_dt + timedelta(minutes=45)

            breakdown = calc.calculate_fee(veh.vehicle_type, entry_dt, exit_dt)
            t_id = f"PKT-{uuid.uuid4().hex[:8].upper()}"
            rec = ParkingRecord(
                ticket_id=t_id,
                vehicle_id=veh.id,
                slot_id=slot.id,
                user_id=veh.account_id,
                entry_time=entry_dt,
                exit_time=exit_dt,
                duration_minutes=breakdown.duration_minutes,
                calculated_fee=breakdown.subtotal,
                discount_amount=breakdown.discount_amount,
                final_fee=breakdown.final_amount,
                record_status="COMPLETED",
            )
            db.session.add(rec)
            db.session.flush()

            is_pending = days_ago == 0 and idx == sessions_count - 1
            pay = Payment(
                payment_reference=f"PAY-{uuid.uuid4().hex[:8].upper()}",
                parking_record_id=rec.id,
                user_id=veh.account_id,
                vehicle_registration=veh.registration_number,
                ticket_id=t_id,
                slot_number=slot.slot_number,
                duration_display=breakdown.duration_display,
                base_amount=breakdown.initial_charge,
                additional_charges=round(breakdown.additional_hours_charge + breakdown.late_night_charge, 2),
                discount_amount=breakdown.discount_amount,
                total_amount=breakdown.final_amount,
                payment_date=exit_dt,
                payment_method=rng.choice(methods),
                payment_status="PENDING" if is_pending else "PAID",
                receipt_number=None if is_pending else f"RCPT-{uuid.uuid4().hex[:8].upper()}",
            )
            db.session.add(pay)

    # 6. Seed 8 Currently OCCUPIED slots (including 1 overstay > 13h for alert demo)
    active_assignments = [
        (0, "B101", 2.5),
        (1, "A101", 1.5),
        (2, "E201", 3.0),
        (3, "P301", 4.0),
        (4, "B102", 14.0),  # overstayed > 12h
        (5, "A102", 0.8),
        (7, "E202", 2.2),
        (8, "C101", 1.2),
    ]
    for v_idx, s_num, hrs_ago in active_assignments:
        veh = vehicles[v_idx]
        slot = ParkingSlot.query.filter_by(slot_number=s_num).first()
        if slot and veh:
            slot.slot_status = "OCCUPIED"
            slot.current_vehicle_id = veh.id
            veh.vehicle_status = "PARKED"
            rec = ParkingRecord(
                ticket_id=f"PKT-{uuid.uuid4().hex[:8].upper()}",
                vehicle_id=veh.id,
                slot_id=slot.id,
                user_id=veh.account_id,
                entry_time=now - timedelta(hours=hrs_ago),
                record_status="ACTIVE",
            )
            db.session.add(rec)

    # 7. Seed 2 MAINTENANCE slots
    for m_num in ("A108", "B206"):
        m_slot = ParkingSlot.query.filter_by(slot_number=m_num).first()
        if m_slot:
            m_slot.slot_status = "MAINTENANCE"
            m_slot.notes = "Lighting & bay marking inspection"

    # 8. Seed 3 RESERVED slots + Reservations
    res_specs = [
        (users[0].id, vehicles[10].id, "A103", 1, 3, "CONFIRMED"),
        (users[1].id, vehicles[9].id, "P302", 2, 5, "CONFIRMED"),
        (users[2].id, vehicles[6].id, "B201", 3, 6, "CONFIRMED"),
    ]
    for uid, vid, s_num, start_off, end_off, r_status in res_specs:
        r_slot = ParkingSlot.query.filter_by(slot_number=s_num).first()
        r_veh = db.session.get(Vehicle, vid)
        if r_slot and r_veh:
            r_slot.slot_status = "RESERVED"
            r_slot.reservation_status = "RESERVED"
            start_dt = now + timedelta(hours=start_off)
            end_dt = now + timedelta(hours=end_off)
            code = f"RES-{uuid.uuid4().hex[:8].upper()}"
            res = Reservation(
                reservation_code=code,
                user_id=uid,
                vehicle_id=vid,
                slot_id=r_slot.id,
                reservation_date=start_dt.date(),
                start_time=start_dt,
                expected_end_time=end_dt,
                reservation_status=r_status,
                booking_amount=40.0,
                payment_status="PAID",
            )
            db.session.add(res)
            db.session.flush()
            db.session.add(
                Payment(
                    payment_reference=f"PAY-{uuid.uuid4().hex[:8].upper()}",
                    reservation_id=res.id,
                    user_id=uid,
                    vehicle_registration=r_veh.registration_number,
                    ticket_id=code,
                    slot_number=r_slot.slot_number,
                    duration_display=f"{end_off - start_off}h (Booking)",
                    base_amount=40.0,
                    total_amount=40.0,
                    payment_date=now,
                    payment_method="UPI",
                    payment_status="PAID",
                    receipt_number=f"RCPT-{uuid.uuid4().hex[:8].upper()}",
                )
            )

    # 9. Seed Initial Parking Alerts
    db.session.add_all(
        [
            ParkingAlert(
                alert_code=f"ALT-{uuid.uuid4().hex[:8].upper()}",
                alert_type="OVERSTAY_DURATION",
                severity="WARNING",
                related_vehicle=vehicles[4].registration_number,
                slot_id=ParkingSlot.query.filter_by(slot_number="B102").first().id,
                description=f"Vehicle {vehicles[4].registration_number} parked in B102 for over 14 hours.",
                alert_status="OPEN",
            ),
            ParkingAlert(
                alert_code=f"ALT-{uuid.uuid4().hex[:8].upper()}",
                alert_type="SLOT_MAINTENANCE",
                severity="INFO",
                slot_id=ParkingSlot.query.filter_by(slot_number="A108").first().id,
                description="Slot A108 placed under scheduled maintenance.",
                alert_status="OPEN",
            ),
            ParkingAlert(
                alert_code=f"ALT-{uuid.uuid4().hex[:8].upper()}",
                alert_type="PENDING_PAYMENT",
                severity="WARNING",
                related_vehicle="KA01AB1234",
                description="One pending parking exit invoice requires settlement.",
                alert_status="OPEN",
            ),
        ]
    )
    db.session.commit()
