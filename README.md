# Ambiance — Backend (`Ambience-bknd`)

> **Protecting What Matters Most** — Zero-dependency Python REST API, AI Cold-Chain Risk & Arrhenius MKT Engine, India Geo-Routing Allocator, SQLite Time-Series Store, and SAP S/4HANA / EWM Simulator.

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white)
![Stdlib](https://img.shields.io/badge/Dependencies-Python_Stdlib_Only-10B981?style=flat-square)
![SQLite](https://img.shields.io/badge/Database-SQLite3-003B57?style=flat-square&logo=sqlite&logoColor=white)
![SAP](https://img.shields.io/badge/Integration-SAP_BTP_%2F_EWM-0A6ED1?style=flat-square)
![Region](https://img.shields.io/badge/Region-India_Metro_Corridors-F59E0B?style=flat-square)

![Ambiance Backend Architecture](./assets/ambiance-backend-architecture.jpg)

---

## 🌟 Overview

The **Ambiance Backend** powers the climate-governed cold-chain logistics platform for pharmaceutical biologics, vaccines, insulin cartridges, perishable goods, and precision cleanroom components across India.

Built entirely on the **Python Standard Library** (`http.server`, `socketserver`, `sqlite3`, `json`, `math`, `hashlib`), it runs out of the box with **zero external `pip` dependencies** and automatically initializes and seeds its SQLite database on first launch.

---

## 📂 Project Structure

```text
backend/
├── assets/
│   └── ambiance-backend-architecture.jpg  # System & API architecture diagram
├── app.py                                 # HTTP/REST API server, CORS handler & IoT gateway (:8000)
├── ai_engine.py                           # Digital Twin specs, India geocoder, Haversine & Arrhenius MKT
├── database.py                            # SQLite schema (Diagram 5 ERD) & India-centric seed data
├── sap_service.py                         # SAP BTP / S/4HANA OData & SAP EWM bin reservation simulator
├── .gitignore                             # Excludes __pycache__/, *.pyc, *.db, .env
└── README.md                              # Repository documentation
```

---

## ⚙️ Core Engine Modules

### 1. REST API & IoT Gateway (`app.py`)
- Multi-route JSON REST server (`ReusableTCPServer` on `127.0.0.1:8000`) with full CORS headers (`GET`, `POST`, `PUT`, `DELETE`, `OPTIONS`).
- Serves static frontend assets when paired with `../frontend` and exposes `/api/*` endpoints for [`Ambience-frnt`](https://github.com/hariomchoudhary-dev/Ambience-frnt).

### 2. AI Risk Model & India Geo-Allocator (`ai_engine.py`)
- **Digital Twin Storage Analysis (`analyze_product_storage_requirements`)**: Maps commercial product names & categories to safe thermal, humidity, lux, and pressure envelopes with regulatory references (`CDSCO GDP`, `Schedule M`, `WHO PQS`, `IP 2022`, `USP <659>`, `SEMI E78`).
- **"Memory of Every Mile" Risk Engine (`evaluate_sensor_telemetry` & `calculate_mkt`)**:
  - Accumulates thermal excursion exposure in **degree-minutes** ($\sum \Delta T \times \Delta t$) rather than resetting per reading.
  - Computes **Arrhenius Mean Kinetic Temperature (MKT)** using USP `<1150>` activation energy ($83.144\text{ kJ/mol}$).
  - Generates prescriptive corrective actions and supports **Diagram 6 Lifecycle Recovery** (`can_recover = True` when telemetry returns inside safe thresholds).
- **India Address & PIN Geo-Routing (`resolve_india_address_coordinates`, `calculate_haversine_distance_km`, `estimate_india_transit_time`)**:
  - Resolves Indian metro cities, pharma SEZs (*Genome Valley*, *Chakan MIDC*, *Pithampur*, *Baddi*, *Sriperumbudur*, etc.), 6-digit postal PIN prefixes (`11xxxx`–`85xxxx`), and raw GPS coordinates.
  - Ranks certified warehouses by Haversine distance, transit corridor (*Intra-City Express*, *NH-44 / NH-48 Reefer*, *Inter-State Air/Express*), climate fit, and readiness score.

### 3. Database Schema & Seed Data (`database.py`)
Auto-creates `ambience.db` with 9 relational tables (`companies`, `products`, `vendors`, `bookings`, `sensors`, `readings`, `alerts`, `handoff_logs`, `sap_audit_logs`) pre-seeded with:
- **4 Indian Pharma Companies**: Bharat BioTherapeutics (Hyderabad), Serovax LifeSciences (Pune), Biocrest Integrated Pharma (Bengaluru), Himalayan Herbal Bio-Formulations (Baddi).
- **8 Accredited Metro Cold-Chain Hubs**: Hyderabad, Bengaluru, Navi Mumbai (JNPT), Delhi NCR (IGI Cargo), Pune (Chakan), Ahmedabad (Changodar), Chennai (Sriperumbudur), and Nagpur (MIHAN SEZ).
- **4 Active Batches, 4 IoT Sensors, 45 Time-Series Readings**, active thermal excursion alerts, SHA-256 tamper-proof custody handoff logs, and SAP audit logs.

### 4. SAP BTP & S/4HANA Integration Simulator (`sap_service.py`)
- `register_batch_in_s4hana`: Executes the 6-step **Diagram 4** OData v4 handshake (`/sap/opu/odata/sap/API_BATCH_SRV/Batch` + `BAPI_BATCH_CREATE`).
- `book_vendor_storage_ewm`: Reserves compliant **SAP EWM** storage bins (e.g., `EWM-BIN-DEL-T2-B08`).
- `trigger_sap_quality_notification`: Logs automated deviation alerts into `sap_audit_logs`.

---

## 🔄 Sensor-to-Alert & Recovery Pipeline

```mermaid
flowchart LR
    S[IoT Telemetry / Simulator] --> API[POST /api/sensors/telemetry or /api/simulate/reading]
    API --> DB[(SQLite readings)]
    DB --> AI[ai_engine.evaluate_sensor_telemetry]
    AI --> MKT[Arrhenius MKT + Cumulative Heat °C·min]
    MKT -- Breach Detected --> RISK[Status: At risk + Alert + Prescriptive Action]
    MKT -- Conditions Normalized --> REC[Diagram 6 Recovery -> Restore Previous Status]
```

---

## 🔌 REST API Endpoints

### `GET` Endpoints
| Endpoint | Description |
| :--- | :--- |
| `GET /api/status` | System health, SAP BTP layer status, and live batch/alert/sensor metrics |
| `GET /api/companies` | List registered Indian pharma manufacturers |
| `GET /api/products` | List all batches with Digital Twin climate specs |
| `GET /api/products/<batch_id>` | Detailed batch view with readings, alerts, bookings, and SHA-256 handoff logs |
| `GET /api/vendors` | List all 8 accredited Indian cold-chain hubs ordered by readiness score |
| `GET /api/bookings` | List SAP EWM storage bin reservations |
| `GET /api/sensors` | List IoT probes and battery/online status |
| `GET /api/sensors/readings?batch_id=...` | Fetch time-series telemetry & AI evaluation for a batch |
| `GET /api/alerts` | List active/resolved excursions (supports `?status=ACTIVE`) |
| `GET /api/handoff-logs` | Fetch tamper-proof custody chain records |
| `GET /api/sap/audit-logs` | Inspect OData v4 / BAPI transaction logs |
| `GET /api/reports/batch/<batch_id>` | Generate GDP / FDA 21 CFR Part 11 compliance report payload |

### `POST` Endpoints
| Endpoint | Description |
| :--- | :--- |
| `POST /api/ai/storage-analysis` | Predict climate bounds & regulatory standards from product name/category |
| `POST /api/products` | Register new batch + run 6-step SAP S/4HANA OData handshake |
| `POST /api/vendors/match` | Geocode client/origin address and rank nearest climate-compatible Indian hubs |
| `POST /api/bookings` | Lock warehouse slot, assign SAP EWM bin, and transition batch to `Booked` |
| `POST /api/sensors/telemetry` | Ingest raw IoT reading, compute MKT & cumulative heat, trigger/recover alerts |
| `POST /api/simulate/reading` | Trigger `normal`, `heat_spike`, `freeze_spike`, `humidity_breach`, or `recover` scenarios |
| `POST /api/alerts/<alert_id>/resolve` | Execute corrective action and restore batch to its prior lifecycle status |
| `POST /api/products/<batch_id>/status` | Transition batch lifecycle status (`Registered` → `Booked` → `In transit` → `In storage` → `Delivered`) |

---

## 🚀 Quick Start

### 1. Prerequisites
- **Python 3.10+** (No `pip install` needed — uses Python standard library only)

### 2. Initialize Database & Run Server
```bash
# Optional: explicitly re-seed ambience.db
python database.py

# Start the REST API server on http://localhost:8000
python app.py
```

Verify health in your browser or terminal:
```bash
curl http://localhost:8000/api/status
```

---

## ☁️ Deployment Notes (Separate Hosting)
- **Port & Host Binding:** `app.py` currently binds to `("127.0.0.1", 8000)`. For cloud PaaS deployments (Render, Railway, Fly.io), update `server_address` to `("0.0.0.0", int(os.environ.get("PORT", 8000)))`.
- **Frontend Pairing:** CORS headers (`Access-Control-Allow-Origin: *`) are already enabled for cross-origin requests from [`Ambience-frnt`](https://github.com/hariomchoudhary-dev/Ambience-frnt).

---

*Ambiance — Protecting What Matters Most.*
