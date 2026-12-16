import sqlite3
import os
import json
import hashlib
import hmac
from datetime import datetime, timedelta, timezone

from env_loader import get_env

_raw_db_path = get_env("AMBIANCE_DB_PATH", "ambience.db")
DB_PATH = _raw_db_path if os.path.isabs(_raw_db_path) else os.path.join(os.path.dirname(__file__), _raw_db_path)

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db(force_reseed=False):
    conn = get_connection()
    cur = conn.cursor()

    if force_reseed:
        cur.execute("DROP TABLE IF EXISTS readings")
        cur.execute("DROP TABLE IF EXISTS alerts")
        cur.execute("DROP TABLE IF EXISTS handoff_logs")
        cur.execute("DROP TABLE IF EXISTS bookings")
        cur.execute("DROP TABLE IF EXISTS sensors")
        cur.execute("DROP TABLE IF EXISTS products")
        cur.execute("DROP TABLE IF EXISTS vendors")
        cur.execute("DROP TABLE IF EXISTS companies")
        cur.execute("DROP TABLE IF EXISTS sap_audit_logs")

    # DIAGRAM 5: Database (ER) Diagram
    # 1. Company: company_id (PK), name, email, city, state, address, lat, lon, created_at
    cur.execute("""
    CREATE TABLE IF NOT EXISTS companies (
        company_id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        email TEXT NOT NULL,
        city TEXT DEFAULT 'Hyderabad',
        state TEXT DEFAULT 'Telangana',
        address TEXT DEFAULT 'Genome Valley, Shamirpet',
        lat REAL DEFAULT 17.6520,
        lon REAL DEFAULT 78.5830,
        created_at TEXT NOT NULL
    );
    """)

    # 2. Product / Batch: batch_id (PK), company_id (FK), name, quantity, unit, mfg_date, storage_spec
    # Lifecycle columns: status, previous_status, sap_batch_id, sap_status, origin/dest
    cur.execute("""
    CREATE TABLE IF NOT EXISTS products (
        batch_id TEXT PRIMARY KEY,
        company_id TEXT NOT NULL,
        name TEXT NOT NULL,
        quantity INTEGER NOT NULL,
        unit TEXT NOT NULL DEFAULT 'vials',
        mfg_date TEXT NOT NULL,
        storage_spec TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'Registered',
        previous_status TEXT DEFAULT 'Registered',
        sap_batch_id TEXT,
        sap_status TEXT DEFAULT 'SYNCED_S4HANA',
        origin_address TEXT DEFAULT 'Hyderabad Biotech Plant 3',
        destination_address TEXT DEFAULT 'AIIMS Hospital, New Delhi',
        destination_lat REAL DEFAULT 28.5672,
        destination_lon REAL DEFAULT 77.2100,
        current_location TEXT DEFAULT 'Hyderabad Staging Bay',
        created_at TEXT NOT NULL,
        FOREIGN KEY (company_id) REFERENCES companies(company_id)
    );
    """)

    # 3. Vendor: vendor_id (PK), name, location, city, state, lat, lon, capacity, sap_partner_id
    cur.execute("""
    CREATE TABLE IF NOT EXISTS vendors (
        vendor_id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        location TEXT NOT NULL,
        city TEXT NOT NULL,
        state TEXT NOT NULL,
        lat REAL NOT NULL,
        lon REAL NOT NULL,
        capacity INTEGER NOT NULL,
        sap_partner_id TEXT NOT NULL,
        climate_specs TEXT NOT NULL,
        readiness_score REAL NOT NULL DEFAULT 98.5,
        available_slots INTEGER NOT NULL DEFAULT 150,
        rate_per_day_inr REAL NOT NULL DEFAULT 3500.0
    );
    """)

    # 4. Booking: booking_id (PK), batch_id (FK), vendor_id (FK), status, start / end date
    cur.execute("""
    CREATE TABLE IF NOT EXISTS bookings (
        booking_id TEXT PRIMARY KEY,
        batch_id TEXT NOT NULL,
        vendor_id TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'CONFIRMED',
        start_date TEXT NOT NULL,
        end_date TEXT NOT NULL,
        sap_ewm_bin TEXT,
        distance_km REAL DEFAULT 0.0,
        created_at TEXT NOT NULL,
        FOREIGN KEY (batch_id) REFERENCES products(batch_id),
        FOREIGN KEY (vendor_id) REFERENCES vendors(vendor_id)
    );
    """)

    # 5. Sensor: sensor_id (PK), type, location, batch_id, battery_pct, status, last_seen
    cur.execute("""
    CREATE TABLE IF NOT EXISTS sensors (
        sensor_id TEXT PRIMARY KEY,
        type TEXT NOT NULL,
        location TEXT NOT NULL,
        batch_id TEXT,
        battery_pct INTEGER DEFAULT 95,
        status TEXT DEFAULT 'ONLINE',
        last_seen TEXT,
        FOREIGN KEY (batch_id) REFERENCES products(batch_id)
    );
    """)

    # 6. Reading: reading_id (PK), sensor_id (FK), booking_id (FK), value, timestamp
    cur.execute("""
    CREATE TABLE IF NOT EXISTS readings (
        reading_id TEXT PRIMARY KEY,
        sensor_id TEXT NOT NULL,
        booking_id TEXT,
        batch_id TEXT NOT NULL,
        temp_value REAL NOT NULL,
        humidity_value REAL NOT NULL,
        light_value REAL NOT NULL,
        pressure_value REAL NOT NULL,
        timestamp TEXT NOT NULL,
        FOREIGN KEY (sensor_id) REFERENCES sensors(sensor_id),
        FOREIGN KEY (booking_id) REFERENCES bookings(booking_id),
        FOREIGN KEY (batch_id) REFERENCES products(batch_id)
    );
    """)

    # 7. Alert: alert_id (PK), batch_id (FK), reading_id (FK), severity, action, reason, status
    cur.execute("""
    CREATE TABLE IF NOT EXISTS alerts (
        alert_id TEXT PRIMARY KEY,
        batch_id TEXT NOT NULL,
        reading_id TEXT,
        severity TEXT NOT NULL,
        action TEXT NOT NULL,
        reason TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'ACTIVE',
        created_at TEXT NOT NULL,
        resolved_at TEXT,
        FOREIGN KEY (batch_id) REFERENCES products(batch_id),
        FOREIGN KEY (reading_id) REFERENCES readings(reading_id)
    );
    """)

    # Trusted Custody Handoff Logs (Step 7-8: "Door-to-door Visibility")
    cur.execute("""
    CREATE TABLE IF NOT EXISTS handoff_logs (
        log_id TEXT PRIMARY KEY,
        batch_id TEXT NOT NULL,
        stage TEXT NOT NULL,
        location TEXT NOT NULL,
        custodian TEXT NOT NULL,
        timestamp TEXT NOT NULL,
        hash TEXT NOT NULL,
        notes TEXT,
        FOREIGN KEY (batch_id) REFERENCES products(batch_id)
    );
    """)

    # SAP Integration logs (DIAGRAM 4: React -> Backend API -> SAP BTP -> S/4HANA)
    cur.execute("""
    CREATE TABLE IF NOT EXISTS sap_audit_logs (
        log_id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TEXT NOT NULL,
        service TEXT NOT NULL,
        endpoint TEXT NOT NULL,
        method TEXT NOT NULL,
        status_code INTEGER NOT NULL,
        payload TEXT,
        response TEXT
    );
    """)

    conn.commit()
    seed_initial_data(conn)
    conn.close()

def generate_hash(data_str: str) -> str:
    secret = get_env("AMBIANCE_CUSTODY_HASH_SECRET", "")
    if secret:
        return hmac.new(secret.encode("utf-8"), data_str.encode("utf-8"), hashlib.sha256).hexdigest()[:16]
    return hashlib.sha256(data_str.encode("utf-8")).hexdigest()[:16]

def seed_initial_data(conn):
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM companies")
    if cur.fetchone()[0] > 0:
        return  # already seeded

    now = datetime.now(timezone.utc)
    t_minus_2d = (now - timedelta(days=2)).isoformat()
    t_minus_1d = (now - timedelta(days=1)).isoformat()
    t_now = now.isoformat()

    # Seed Indian Companies / Clients (Step 01)
    companies = [
        ("CMP-IN-101", "Bharat BioTherapeutics Ltd", "supplychain@bharatbio.in", "Hyderabad", "Telangana", "Genome Valley Phase II, Shameerpet, Hyderabad 500078", 17.6520, 78.5830, t_minus_2d),
        ("CMP-IN-102", "Serovax LifeSciences Pvt Ltd", "quality@serovax.co.in", "Pune", "Maharashtra", "Hadapsar Industrial Estate, Pune 411028", 18.5020, 73.9260, t_minus_2d),
        ("CMP-IN-103", "Biocrest Integrated Pharma Ltd", "coldchain@biocrest.com", "Bengaluru", "Karnataka", "Electronic City Phase I, Hosur Road, Bengaluru 560100", 12.8450, 77.6600, t_minus_2d),
        ("CMP-IN-104", "Himalayan Herbal Bio-Formulations", "dispatch@himalayanbio.in", "Baddi", "Himachal Pradesh", "Baddi Industrial Area, Solan District, HP 173205", 30.9578, 76.7914, t_minus_2d)
    ]
    cur.executemany("INSERT INTO companies VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", companies)

    # Seed Indian Vendors Across Major Cities (Step 04 - Diagram 5)
    vendors = [
        (
            "VND-IN-HYD-01",
            "Snowman Cold Logistics — Hyderabad Genome Valley Hub",
            "Plot 22, Genome Valley Phase-II, Shameerpet, Hyderabad, Telangana 500078",
            "Hyderabad",
            "Telangana",
            17.6520,
            78.5830,
            3800,
            "BP-IN-HYD-500081",
            json.dumps({
                "temp_range": "-80°C to +25°C",
                "humidity_control": True,
                "certifications": ["CDSCO GDP", "WHO GDP Annex 5", "ISO 9001:2015"],
                "backup_generators": "Dual 1500 kVA Cummins Diesel Generators + UPS",
                "security": "24/7 CCTV & RFID Multi-factor Airlock"
            }),
            99.2,
            520,
            3800.0
        ),
        (
            "VND-IN-BLR-02",
            "Coldman Logistics — Bengaluru Hoskote Bio-Corridor",
            "KIADB Industrial Area, Hoskote, Bengaluru, Karnataka 562114",
            "Bengaluru",
            "Karnataka",
            13.0699,
            77.7980,
            2900,
            "BP-IN-BLR-560066",
            json.dumps({
                "temp_range": "2°C to 8°C & 15°C to 25°C",
                "humidity_control": True,
                "certifications": ["CDSCO GDP", "US FDA 21 CFR Part 211", "IATA CEIV Pharma"],
                "backup_generators": "Triple Redundant Grid + 1000 kVA Backup",
                "security": "Cleanroom Grade C/D Receiving Bays"
            }),
            98.9,
            340,
            3600.0
        ),
        (
            "VND-IN-BOM-03",
            "TCI Cold Chain Mega-Depot — Navi Mumbai (JNPT Port Gateway)",
            "Plot 14, MIDC Taloja, Navi Mumbai, Maharashtra 410208",
            "Mumbai",
            "Maharashtra",
            19.0430,
            73.1040,
            5200,
            "BP-IN-BOM-400705",
            json.dumps({
                "temp_range": "-25°C to +8°C",
                "humidity_control": True,
                "certifications": ["CDSCO GDP", "WHO GDP", "EU GMP Annex 11"],
                "backup_generators": "Dedicated 2000 kVA Substation + Battery BESS",
                "security": "TAPA FSR Class A Certified Reefer Yard"
            }),
            98.4,
            680,
            4200.0
        ),
        (
            "VND-IN-DEL-04",
            "Blue Dart Apex Cold Hub — IGI Airport Air Cargo Complex",
            "Air Cargo Terminal 2, IGI Airport, New Delhi, Delhi 110037",
            "Delhi NCR",
            "Delhi",
            28.5562,
            77.1000,
            2400,
            "BP-IN-DEL-110037",
            json.dumps({
                "temp_range": "-20°C to +25°C",
                "humidity_control": True,
                "certifications": ["IATA CEIV Pharma", "CDSCO GDP", "NCCD Accredited"],
                "backup_generators": "Airport High-Priority Dedicated Feeder Line",
                "security": "Direct Tarmac Access & Bonded Cold Vault"
            }),
            99.5,
            280,
            4600.0
        ),
        (
            "VND-IN-PUN-05",
            "Mahindra Cold Logistics — Chakan BioPharma Park",
            "Phase 2, Chakan MIDC, Pune, Maharashtra 410501",
            "Pune",
            "Maharashtra",
            18.7606,
            73.8567,
            3200,
            "BP-IN-PUN-410501",
            json.dumps({
                "temp_range": "2°C to 8°C & 15°C to 25°C",
                "humidity_control": True,
                "certifications": ["CDSCO GDP", "WHO PQS Certified", "ISO 13485"],
                "backup_generators": "Dual Caterpillar Diesel Generators",
                "security": "Biometric Access & Nitrogen Purge Vault"
            }),
            98.7,
            410,
            3400.0
        ),
        (
            "VND-IN-AMD-06",
            "Gati Kausar Climate Solutions — Changodar Logistics Hub",
            "Sarkhej-Bavla Highway, Changodar, Ahmedabad, Gujarat 382213",
            "Ahmedabad",
            "Gujarat",
            22.9200,
            72.4400,
            2600,
            "BP-IN-AMD-382213",
            json.dumps({
                "temp_range": "2°C to 8°C & 15°C to 25°C",
                "humidity_control": True,
                "certifications": ["CDSCO GDP", "Indian Pharmacopoeia IP Compliance"],
                "backup_generators": "Solar Microgrid + 800 kVA Generator",
                "security": "Automated Rapid Roller Shutters"
            }),
            97.8,
            390,
            3200.0
        ),
        (
            "VND-IN-MAA-07",
            "Apollo Cold Chain Nexus — Sriperumbudur Corridor",
            "SIPCOT Industrial Park, Sriperumbudur, Chennai, Tamil Nadu 602105",
            "Chennai",
            "Tamil Nadu",
            12.9800,
            79.9400,
            2500,
            "BP-IN-MAA-600027",
            json.dumps({
                "temp_range": "0.5°C to 8°C & 15°C to 25°C",
                "humidity_control": True,
                "certifications": ["CDSCO GDP", "APEDA Approved Cold Chain"],
                "backup_generators": "Dual 1000 kVA Generators with 48h Fuel Reserve",
                "security": "Round-the-clock Security & IoT Gate Monitoring"
            }),
            98.1,
            310,
            3500.0
        ),
        (
            "VND-IN-NAG-08",
            "Central India Multi-Modal Cold Hub — MIHAN SEZ",
            "MIHAN Special Economic Zone, Nagpur, Maharashtra 441108",
            "Nagpur",
            "Maharashtra",
            21.0500,
            79.0500,
            4200,
            "BP-IN-NAG-441108",
            json.dumps({
                "temp_range": "2°C to 8°C & 15°C to 25°C",
                "humidity_control": True,
                "certifications": ["National Centre for Cold-chain Dev (NCCD)", "CDSCO GDP"],
                "backup_generators": "Dedicated SEZ Power Grid + Dual Backup",
                "security": "Multi-Modal Rail-Road Cross-Dock Facility"
            }),
            99.0,
            640,
            3000.0
        )
    ]
    cur.executemany("INSERT INTO vendors VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", vendors)

    # Seed Products / Batches with Indian Origins & Client Delivery Destinations
    batches = [
        (
            "BAT-IN-VAX01",
            "CMP-IN-101",
            "Covaxin-Adjuvanted Bivalent Inactivated Vaccine",
            50000,
            "vials",
            (now - timedelta(days=6)).strftime("%Y-%m-%d"),
            json.dumps({
                "temp_min": 2.0,
                "temp_max": 8.0,
                "humidity_min": 40.0,
                "humidity_max": 65.0,
                "light_max_lux": 80,
                "pressure_min_kpa": 85.0,
                "pressure_max_kpa": 115.0,
                "mkt_threshold": 8.0,
                "standards_ref": "CDSCO Good Distribution Practices, WHO PQS E003, IP 2022",
                "digital_twin_id": "DT-COV-HYD01"
            }),
            "In transit",
            "Booked",
            "SAP-BCH-IN-7011",
            "SYNCED_S4HANA",
            "Bharat Bio Plant, Genome Valley, Hyderabad",
            "AIIMS New Delhi, Ansari Nagar, New Delhi 110029",
            28.5672,
            77.2100,
            "Reefer Freight NH-44: Nagpur-Bhopal Transit Leg",
            t_minus_2d
        ),
        (
            "BAT-IN-MAB02",
            "CMP-IN-102",
            "Trastuzumab Bio-Similar Monoclonal Antibody",
            15000,
            "units",
            (now - timedelta(days=12)).strftime("%Y-%m-%d"),
            json.dumps({
                "temp_min": 2.0,
                "temp_max": 8.0,
                "humidity_min": 35.0,
                "humidity_max": 60.0,
                "light_max_lux": 50,
                "pressure_min_kpa": 90.0,
                "pressure_max_kpa": 110.0,
                "mkt_threshold": 8.0,
                "standards_ref": "CDSCO Biosimilar Guidelines, Schedule M, USP <1150>",
                "digital_twin_id": "DT-TRAST-PUN02"
            }),
            "At risk",
            "In storage",
            "SAP-BCH-IN-7012",
            "SYNCED_S4HANA",
            "Hadapsar BioPlant, Pune",
            "Tata Memorial Hospital, Parel, Mumbai 400012",
            19.0033,
            72.8423,
            "Chakan BioPark Vault Bay 4 (Heat Excursion Logged)",
            t_minus_2d
        ),
        (
            "BAT-IN-INS03",
            "CMP-IN-103",
            "Recombinant Human Glargine Insulin Cartridges",
            30000,
            "cartridges",
            (now - timedelta(days=4)).strftime("%Y-%m-%d"),
            json.dumps({
                "temp_min": 2.0,
                "temp_max": 8.0,
                "humidity_min": 40.0,
                "humidity_max": 65.0,
                "light_max_lux": 100,
                "pressure_min_kpa": 88.0,
                "pressure_max_kpa": 112.0,
                "mkt_threshold": 8.0,
                "standards_ref": "IP 2022 Biological Products, CDSCO Cold-Chain Protocol",
                "digital_twin_id": "DT-INS-BLR03"
            }),
            "In storage",
            "Booked",
            "SAP-BCH-IN-7013",
            "SYNCED_S4HANA",
            "Biocrest Park, Electronic City, Bengaluru",
            "Apollo Hospitals, Greams Road, Chennai 600006",
            13.0604,
            80.2505,
            "Hoskote Bio-Corridor Cold Chamber #2",
            t_minus_1d
        ),
        (
            "BAT-IN-SEMI04",
            "CMP-IN-103",
            "Precision Micro-Optic Optical Bio-Sensors",
            2000,
            "wafers",
            (now - timedelta(days=20)).strftime("%Y-%m-%d"),
            json.dumps({
                "temp_min": 18.0,
                "temp_max": 22.0,
                "humidity_min": 30.0,
                "humidity_max": 40.0,
                "light_max_lux": 30,
                "pressure_min_kpa": 98.0,
                "pressure_max_kpa": 104.0,
                "mkt_threshold": 23.0,
                "standards_ref": "SEMI E78 Cleanroom Standards, ISO 14644-1",
                "digital_twin_id": "DT-SENS-3NM"
            }),
            "Delivered",
            "In transit",
            "SAP-BCH-IN-7014",
            "SYNCED_S4HANA",
            "Whitefield Cleanroom Lab, Bengaluru",
            "IIT Madras Research Park Cleanroom, Chennai",
            12.9900,
            80.2400,
            "Delivered at Client Receiving Cleanroom Dock",
            (now - timedelta(days=3)).isoformat()
        )
    ]
    cur.executemany("INSERT INTO products VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", batches)

    # Seed Bookings
    bookings = [
        (
            "BKG-IN-501",
            "BAT-IN-VAX01",
            "VND-IN-DEL-04",
            "CONFIRMED",
            (now - timedelta(days=2)).strftime("%Y-%m-%d"),
            (now + timedelta(days=10)).strftime("%Y-%m-%d"),
            "EWM-BIN-DEL-T2-B08",
            12.5,
            t_minus_2d
        ),
        (
            "BKG-IN-502",
            "BAT-IN-MAB02",
            "VND-IN-PUN-05",
            "ACTIVE",
            (now - timedelta(days=3)).strftime("%Y-%m-%d"),
            (now + timedelta(days=7)).strftime("%Y-%m-%d"),
            "EWM-BIN-PUN-C04-R01",
            34.2,
            t_minus_2d
        ),
        (
            "BKG-IN-503",
            "BAT-IN-INS03",
            "VND-IN-BLR-02",
            "ACTIVE",
            (now - timedelta(days=1)).strftime("%Y-%m-%d"),
            (now + timedelta(days=14)).strftime("%Y-%m-%d"),
            "EWM-BIN-BLR-H09-S02",
            28.0,
            t_minus_1d
        )
    ]
    cur.executemany("INSERT INTO bookings VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", bookings)

    # Seed Sensors
    sensors = [
        ("SNS-IOT-IN01", "Multi-Sensor (Temp/RH/Light/Pressure)", "Reefer Container #DL-01-TC-9912 (NH-44)", "BAT-IN-VAX01", 96, "ONLINE", t_now),
        ("SNS-IOT-IN02", "Precision Cryo-Logger (Temp/Light)", "Pallet #03 - Chakan Vault Bay 4", "BAT-IN-MAB02", 87, "ALERT", t_now),
        ("SNS-IOT-IN03", "PharmaSense Dual Probe (Temp/RH)", "Pallet #11 - Hoskote Cold Chamber #2", "BAT-IN-INS03", 94, "ONLINE", t_now),
        ("SNS-IOT-IN04", "Cleanroom Micro-Barometer", "Container #KA-04-CR-110 - Client Dock", "BAT-IN-SEMI04", 98, "STANDBY", t_now),
    ]
    cur.executemany("INSERT INTO sensors VALUES (?, ?, ?, ?, ?, ?, ?)", sensors)

    # Seed Readings
    readings = []
    r_count = 0
    base_time = now - timedelta(hours=8)
    for i in range(25):
        reading_time = (base_time + timedelta(minutes=i * 20)).isoformat()
        r_count += 1
        rid = f"RDG-{r_count:05d}"
        t_val = round(4.3 + (0.2 if i % 2 == 0 else -0.2), 2)
        h_val = round(52.0 + (1.0 if i % 3 == 0 else -0.8), 1)
        readings.append((rid, "SNS-IOT-IN01", "BKG-IN-501", "BAT-IN-VAX01", t_val, h_val, 15.0, 101.3, reading_time))

    # Monoclonal antibody readings with spike to 9.3°C
    base_time_mab = now - timedelta(hours=6)
    for i in range(20):
        reading_time = (base_time_mab + timedelta(minutes=i * 18)).isoformat()
        r_count += 1
        rid = f"RDG-{r_count:05d}"
        if i < 14:
            t_val = round(4.6 + (0.2 if i % 2 == 0 else -0.2), 2)
            h_val = 48.0
        elif i == 14:
            t_val = 8.1
            h_val = 55.0
        elif i == 15:
            t_val = 8.9
            h_val = 59.0
        elif i == 16:
            t_val = 9.3  # peak excursion!
            h_val = 62.0
        elif i == 17:
            t_val = 9.1
            h_val = 61.0
        elif i == 18:
            t_val = 8.7
            h_val = 58.0
        else:
            t_val = 8.4
            h_val = 56.0
        readings.append((rid, "SNS-IOT-IN02", "BKG-IN-502", "BAT-IN-MAB02", t_val, h_val, 25.0, 101.0, reading_time))

    cur.executemany("INSERT INTO readings VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", readings)

    # Seed Active Alert for BAT-IN-MAB02
    alerts = [
        (
            "ALT-IN-901",
            "BAT-IN-MAB02",
            f"RDG-{r_count-3:05d}",
            "CRITICAL",
            "Initiate auxiliary chiller on Chakan Bay 4; verify secondary insulation; divert batch to standby Cold Vault B if temp does not drop below 7.5°C within 15 mins.",
            "Temperature exceeded CDSCO/USP upper limit (9.3°C vs 8.0°C max). Cumulative exposure: 38.4 °C·min. Memory of Every Mile triggered.",
            "ACTIVE",
            (now - timedelta(minutes=40)).isoformat(),
            None
        )
    ]
    cur.executemany("INSERT INTO alerts VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", alerts)

    # Seed Tamper-Proof Handoff Logs
    h_logs = [
        (
            "HL-IN-01",
            "BAT-IN-VAX01",
            "Factory Dispatch & Calibration",
            "Bharat Bio Plant, Genome Valley, Hyderabad",
            "Dr. Rajesh Sharma (Lead Quality Assurance)",
            (now - timedelta(hours=36)).isoformat(),
            generate_hash("BAT-IN-VAX01:HYD:DISPATCH"),
            "Batch cleared under CDSCO Form 28 / Schedule M guidelines. Calibrated IoT probe SNS-IOT-IN01 attached."
        ),
        (
            "HL-IN-02",
            "BAT-IN-VAX01",
            "Custody Transfer to National Highway Carrier",
            "Hyderabad Loading Bay Gate 3",
            "Capt. Gurpreet Singh (TCI Cold Transport)",
            (now - timedelta(hours=28)).isoformat(),
            generate_hash("BAT-IN-VAX01:CARRIER_TRANSFER"),
            "Carrier vehicle reefer pre-chilled to 4.0°C. Digital tamper seal TS-IND-8812 verified intact."
        ),
        (
            "HL-IN-03",
            "BAT-IN-VAX01",
            "Mid-Route Cold Check - Nagpur SEZ Hub",
            "MIHAN Transit Cross-Dock, Nagpur",
            "Anand Kulkarni (Cold Depot Supervisor)",
            (now - timedelta(hours=14)).isoformat(),
            generate_hash("BAT-IN-VAX01:NAGPUR_CHECK"),
            "Intermediate temperature audit: 4.2°C nominal. Battery health 96%."
        )
    ]
    cur.executemany("INSERT INTO handoff_logs VALUES (?, ?, ?, ?, ?, ?, ?, ?)", h_logs)

    # Seed SAP BTP Integration Audit Logs
    sap_logs = [
        (
            (now - timedelta(hours=48)).isoformat(),
            "SAP_BTP_INTEGRATION_SUITE",
            "/sap/opu/odata/sap/API_BATCH_SRV/Batch",
            "POST",
            201,
            json.dumps({"Batch": "BAT-IN-VAX01", "Material": "MAT-COVAXIN-01", "Plant": "IN10"}),
            json.dumps({"d": {"Batch": "SAP-BCH-IN-7011", "Status": "CONFIRMED"}})
        ),
        (
            (now - timedelta(hours=48)).isoformat(),
            "SAP_S4HANA_EWM",
            "/sap/opu/odata/sap/API_EWM_BIN_SRV/StorageBinReservation",
            "POST",
            200,
            json.dumps({"Batch": "BAT-IN-VAX01", "VendorBP": "BP-IN-DEL-110037"}),
            json.dumps({"d": {"AssignedStorageBin": "EWM-BIN-DEL-T2-B08", "Status": "RESERVED"}})
        )
    ]
    cur.executemany("INSERT INTO sap_audit_logs (timestamp, service, endpoint, method, status_code, payload, response) VALUES (?, ?, ?, ?, ?, ?, ?)", sap_logs)

    conn.commit()

if __name__ == "__main__":
    init_db(force_reseed=True)
    print("Indian-centric database initialized with vendors across major metros successfully!")
