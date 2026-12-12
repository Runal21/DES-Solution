# DES Solution 2.0 (DevEnviroSmart Solution 2.0)

**DES Solution 2.0** revamps the original DES Soln Django portal into a live **India Solid Waste Management (SWM) Rules, 2026** compliance, geospatial telemetry, and multimodal/multilingual AI platform.

## What's New in 2.0 (Phase 1 MVP)

1. **Compliance Engine (`compliance` app)**
   - **Role-Based Access Control (RBAC):** `CITIZEN`, `BWG_ADMIN`, `WARD_OFFICER`, and `RECYCLER` roles (`UserProfile`).
   - **Bulk Waste Generator (BWG) Eligibility Engine:** Automatic evaluation against India SWM 2026 thresholds (`>= 20,000 sqm` built-up area, `>= 40,000 L/day` water consumption, or `>= 100 kg/day` waste) via `POST /api/v1/bwg/eligibility-check/`.
   - **4-Stream Daily Waste Ledger:** Segregated tracking for **Wet**, **Dry**, **Sanitary**, and **Special Care** (domestic hazardous) streams plus unsegregated waste, purity percentages, and CSV compliance exports (`GET /api/v1/analytics/ward-summary/`).
   - **Digital QR Pickup Manifests & EBWGR Audit Logs:** Immutable `ManifestAuditLog` transitions (`CREATED -> PICKED_UP -> RECEIVED_AT_MRF -> VERIFIED / REJECTED`), on-demand PNG QR codes (`GET /api/v1/manifests/<uuid>/qr/`), and wet-waste Extended Bulk Waste Generator Responsibility (`WetWasteProcessingLog`) tracking.

2. **PostGIS Telemetry & Async Alerts (`telemetry` app)**
   - Spatial `SmartBin` (`PointField(srid=4326)`), vehicle GPS, and weighbridge telemetry ingestion (`POST /api/v1/telemetry/bin/`).
   - Geospatial radius lookup via PostGIS (`GET /api/v1/bins/nearby/?lat=...&lng=...&radius_km=...`).
   - Asynchronous **Celery + Redis** alert pipeline (`process_telemetry_alerts`) triggering `BIN_OVERFLOW` (`>= 85%` fill) and `ROUTE_DEVIATION` alerts.

3. **Multimodal & Multilingual AI (`desagent` app)**
   - Photo + text 4-stream waste classification and guidance grounded in India SWM Rules 2026, Plastic EPR, and E-Waste Rules in **English (`en`)**, **Hindi (`hi`)**, and **Marathi (`mr`)** via `POST /api/v1/desagent/query/` and `/desagent-chatbot`.

4. **2026 Animated Glassmorphic UI & Module Fixes**
   - Unified dark eco-tech glassmorphic UI (`static/css/des2026.css`, `static/js/des2026.js`), custom 4-stream vector emblem (`des2_logo.svg`) with hover full-form popover (**DevEnviroSmart Solution 2.0**), interactive Command Center (`/dashboard/`), and bug fixes across `home`, `article`, `forumpost`, and `feedback` modules.

## Local Setup (PostgreSQL + PostGIS + Redis + Celery)

1. **Prerequisites:** Python 3.12+, PostgreSQL 17 with PostGIS enabled (`CREATE EXTENSION postgis;`), and Redis (`127.0.0.1:6379`).
2. **Environment & Dependencies:**
   ```bash
   python -m venv .venv
   # Activate venv, then:
   pip install -r requirements.txt
   copy .env.example .env
   ```
3. **Database Migrations & Demo Data:**
   ```bash
   python manage.py migrate
   python manage.py seed_demo_data
   python manage.py collectstatic --noinput
   ```
4. **Run Background Worker & Server:**
   ```bash
   celery -A DESSoln worker --pool=solo -l info
   python manage.py runserver 127.0.0.1:8000
   ```
   *(Or run `start_dev.bat` on Windows to launch Redis, Celery, and Django together.)*

5. **Run Verification Suite:**
   ```bash
   pytest -v
   ```

## Demo Accounts (from `seed_demo_data`)
- **Ward Officer (Staff):** `admin` / `Admin1234!`
- **BWG Admin:** `bwg_demo` / `Pass1234!`
- **Citizen:** `citizen_demo` / `Pass1234!`

## License
This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
