# Parking Management System

An Advanced Python Programming academic project implementing a full-stack, **rule-based** Parking Management System & Vehicle Monitoring web application using **Flask, SQLite/PostgreSQL, SQLAlchemy, Flask-Login, Pandas, NumPy, Matplotlib, Seaborn, and ReportLab** — strictly without Machine Learning, AI, or pre-trained models.

## Key Features
- **Rule-Based Slot Allocation (`ParkingSlotManager`)**: Category compatibility matching, preferred zone lookup, reservation honoring, and atomic double-allocation prevention.
- **Parking Fee Engine (`ParkingFeeCalculator`)**: Polymorphic pricing strategies with first-hour + incremental hourly rates, exact hourly boundary handling (`ceil`), late-night surcharges, daily max caps, and discount rules.
- **Transaction Orchestration (`TransactionProcessor`)**: End-to-end vehicle entry & exit workflows, unique `PKT-*` ticket issuance, duplicate-entry blocking, and automated slot release.
- **Conflict-Free Reservations (`ReservationManager`)**: Overlap-window validation, instant `RESERVED` sync, cancellation refunds, and grace-window expiration.
- **Live Parking Monitor & Alerts (`AlertManager`)**: Database-polled color-coded visual slot grid (`AVAILABLE`, `OCCUPIED`, `RESERVED`, `MAINTENANCE`) and deterministic operational alerts.
- **Pandas & NumPy Statistical Analytics (`ParkingAnalyticsEngine`)**: Duration stats (mean, median, min, max, std), peak hours, zone/floor utilization, and revenue trends.
- **CSV Bulk Import & Downloadable CSV/PDF Reports (`ReportGenerator`)**: Validated CSV vehicle uploads (5 MB max) and downloadable Pandas CSV + ReportLab PDF reports with Matplotlib/Seaborn charts.
- **Role-Based Access Control**: Flask-Login authentication with secure password hashing (`ADMIN` vs `USER`).

## Local Setup

```bash
cd parking_management_system
python -m venv .venv
# Windows:
.venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5000` in your browser.

### Demo Accounts (Seeded Automatically)
- **Admin:** `admin` / `admin123`
- **Standard Driver:** `aarav` / `user123`

### Running Tests
```bash
pytest -v
```

## Cloud Deployment (Public HTTPS URL)

### Option A: Render (Recommended — Free Tier + Managed PostgreSQL)
This repository includes a ready-to-use `render.yaml` Blueprint, `Procfile`, and `runtime.txt`:
1. Push this `parking_management_system` folder to a GitHub repository.
2. Sign in to [Render](https://dashboard.render.com) → **New +** → **Blueprint** → connect your GitHub repository.
3. Render automatically provisions the `parking-management-system` web service (`gunicorn app:app`), `parking-db` PostgreSQL database, `SECRET_KEY`, and `/health` check, giving you a public `https://parking-management-system-*.onrender.com` URL.

### Option B: PythonAnywhere (Persistent SQLite, No Credit Card)
1. Upload the project files or clone from GitHub into `/home/<username>/parking_management_system`.
2. Create a virtualenv and run `pip install -r requirements.txt`.
3. In the **Web** tab, create a Manual config web app (`Python 3.12`) and point the WSGI configuration file to `wsgi.py` (`from app import app as application`).
4. Set environment variables (`SECRET_KEY`, `FLASK_ENV=production`, `SESSION_COOKIE_SECURE=true`) and reload.
