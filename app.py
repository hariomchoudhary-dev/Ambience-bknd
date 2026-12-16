import http.server
import socketserver
import json
import urllib.parse
import os
import sys
from datetime import datetime, timezone, timedelta

# Ensure local backend modules can be imported
sys.path.insert(0, os.path.dirname(__file__))

from env_loader import get_env
from database import get_connection, init_db, generate_hash
from ai_engine import (
    analyze_product_storage_requirements, 
    evaluate_sensor_telemetry,
    calculate_haversine_distance_km,
    resolve_india_address_coordinates,
    estimate_india_transit_time
)
from sap_service import SAPIntegrationSuite

HOST = get_env("AMBIANCE_HOST", "127.0.0.1")
PORT = int(get_env("PORT") or get_env("AMBIANCE_PORT", "8000"))
_raw_frontend_dir = get_env("AMBIANCE_FRONTEND_DIR", "../frontend")
FRONTEND_DIR = os.path.abspath(_raw_frontend_dir if os.path.isabs(_raw_frontend_dir) else os.path.join(os.path.dirname(__file__), _raw_frontend_dir))
CORS_ALLOW_ORIGIN = get_env("CORS_ALLOW_ORIGIN", "*")

sap_suite = SAPIntegrationSuite(get_connection)

class AmbianceApiHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=FRONTEND_DIR, **kwargs)

    def _is_authorized(self) -> bool:
        if get_env("AMBIANCE_REQUIRE_API_KEY", "false").lower() != "true":
            return True
        expected_key = get_env("AMBIANCE_API_SECRET", "")
        if not expected_key:
            return True
        header_key = self.headers.get("X-API-Key", "")
        auth_header = self.headers.get("Authorization", "")
        bearer_key = auth_header[7:].strip() if auth_header.startswith("Bearer ") else ""
        return header_key == expected_key or bearer_key == expected_key

    def _send_json(self, data, status_code=200):
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", CORS_ALLOW_ORIGIN)
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-API-Key")
        self.end_headers()
        self.wfile.write(json.dumps(data, indent=2).encode("utf-8"))

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", CORS_ALLOW_ORIGIN)
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization, X-API-Key")
        self.end_headers()

    def _read_body_json(self):
        try:
            content_length = int(self.headers.get("Content-Length", 0))
            if content_length > 0:
                raw_body = self.rfile.read(content_length).decode("utf-8")
                return json.loads(raw_body)
            return {}
        except Exception:
            return {}

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        query = urllib.parse.parse_qs(parsed.query)

        # API routing
        if path.startswith("/api/"):
            if not self._is_authorized():
                self._send_json({"error": "Unauthorized: invalid or missing API key"}, 401)
                return
            try:
                self.handle_api_get(path, query)
            except Exception as e:
                import traceback
                traceback.print_exc()
                self._send_json({"error": str(e)}, 500)
            return

        # Serve public non-secret frontend runtime config from .env
        if path == "/env.js":
            public_env = {
                "API_BASE_URL": get_env("AMBIANCE_API_BASE_URL", ""),
                "API_PREFIX": get_env("AMBIANCE_API_PREFIX", "/api"),
                "APP_ENV": get_env("AMBIANCE_APP_ENV", "development"),
                "QP_ROLE_LABEL": get_env("AMBIANCE_QP_ROLE_LABEL", "Certified Qualified Person (QP) / S/4HANA Quality Lead"),
                "DEFAULT_BATCH_ID": get_env("AMBIANCE_DEFAULT_BATCH_ID", "BAT-IN-VAX01"),
                "DEFAULT_COMPANY_ID": get_env("AMBIANCE_DEFAULT_COMPANY_ID", "CMP-IN-101")
            }
            js_payload = f"window.__AMBIANCE_ENV__ = {json.dumps(public_env)};\n"
            self.send_response(200)
            self.send_header("Content-Type", "application/javascript; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(js_payload.encode("utf-8"))
            return

        # Serve frontend static assets (default)
        if path == "/" or path == "":
            self.path = "/index.html"
        return super().do_GET()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        if path.startswith("/api/"):
            if not self._is_authorized():
                self._send_json({"error": "Unauthorized: invalid or missing API key"}, 401)
                return
            try:
                self.handle_api_post(path)
            except Exception as e:
                import traceback
                traceback.print_exc()
                self._send_json({"error": str(e)}, 500)
            return

        self._send_json({"error": "Not Found"}, 404)

    def handle_api_get(self, path: str, query: dict):
        conn = get_connection()
        cur = conn.cursor()

        # 1. System Health & Stats (DIAGRAM 1)
        if path == "/api/status":
            cur.execute("SELECT COUNT(*) FROM products")
            total_batches = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM products WHERE status = 'At risk'")
            at_risk_batches = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM alerts WHERE status = 'ACTIVE'")
            active_alerts = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM sensors WHERE status = 'ONLINE'")
            online_sensors = cur.fetchone()[0]
            cur.execute("SELECT COUNT(*) FROM readings")
            total_readings = cur.fetchone()[0]

            data = {
                "system": "Ambiance Intelligent Cold-Chain & Environmental Platform",
                "version": "2.4.0-enterprise",
                "status": "HEALTHY",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "layers": {
                    "presentation": "React SPA (Enterprise Fiori & Tailwind)",
                    "application": "Python / Node REST API & AI Risk Model",
                    "iot_gateway": "MQTT / HTTPS Ingestion Stream Active",
                    "database": "Relational & Time-Series Engine (SQLite/PostgreSQL)",
                    "sap_btp": {
                        "status": "CONNECTED",
                        "tenant": get_env("SAP_BTP_TENANT", "SAP-BTP-EU10-PRD"),
                        "integration_suite": "ACTIVE",
                        "cloud_connector": "TUNNEL_ESTABLISHED",
                        "s4hana_core": get_env("SAP_S4HANA_SYSTEM", "S/4HANA 2023 FPS02 - ONLINE")
                    }
                },
                "metrics": {
                    "total_batches": total_batches,
                    "at_risk_batches": at_risk_batches,
                    "active_alerts": active_alerts,
                    "online_sensors": online_sensors,
                    "total_readings": total_readings
                }
            }
            conn.close()
            self._send_json(data)
            return

        # 2. Companies (STEP 01)
        if path == "/api/companies":
            cur.execute("SELECT * FROM companies ORDER BY created_at DESC")
            rows = [dict(r) for r in cur.fetchall()]
            conn.close()
            self._send_json(rows)
            return

        # 3. Products / Batches (STEPS 02-03, DIAGRAM 5 & 6)
        if path == "/api/products":
            cur.execute("""
            SELECT p.*, c.name as company_name 
            FROM products p 
            LEFT JOIN companies c ON p.company_id = c.company_id 
            ORDER BY p.created_at DESC
            """)
            rows = []
            for r in cur.fetchall():
                d = dict(r)
                try:
                    d["storage_spec"] = json.loads(d["storage_spec"])
                except Exception:
                    pass
                rows.append(d)
            conn.close()
            self._send_json(rows)
            return

        if path.startswith("/api/products/"):
            batch_id = path.split("/api/products/")[1].split("/")[0]
            cur.execute("""
            SELECT p.*, c.name as company_name, c.email as company_email 
            FROM products p 
            LEFT JOIN companies c ON p.company_id = c.company_id 
            WHERE p.batch_id = ?
            """, (batch_id,))
            row = cur.fetchone()
            if not row:
                conn.close()
                self._send_json({"error": "Batch not found"}, 404)
                return

            batch_data = dict(row)
            try:
                batch_data["storage_spec"] = json.loads(batch_data["storage_spec"])
            except Exception:
                pass

            # Fetch recent readings
            cur.execute("SELECT * FROM readings WHERE batch_id = ? ORDER BY timestamp ASC", (batch_id,))
            readings = [dict(r) for r in cur.fetchall()]

            # Evaluate AI telemetry & cumulative exposure
            ai_eval = evaluate_sensor_telemetry(batch_data, readings)
            batch_data["telemetry_evaluation"] = ai_eval

            # Fetch active alerts for this batch
            cur.execute("SELECT * FROM alerts WHERE batch_id = ? ORDER BY created_at DESC", (batch_id,))
            batch_data["alerts"] = [dict(r) for r in cur.fetchall()]

            # Fetch booking info if exists
            cur.execute("""
            SELECT b.*, v.name as vendor_name, v.location as vendor_location, v.sap_partner_id 
            FROM bookings b 
            LEFT JOIN vendors v ON b.vendor_id = v.vendor_id 
            WHERE b.batch_id = ?
            """, (batch_id,))
            bk_row = cur.fetchone()
            batch_data["booking"] = dict(bk_row) if bk_row else None

            conn.close()
            self._send_json(batch_data)
            return

        # 4. Vendors (STEPS 04-06)
        if path == "/api/vendors":
            cur.execute("SELECT * FROM vendors ORDER BY readiness_score DESC")
            rows = []
            for r in cur.fetchall():
                d = dict(r)
                try:
                    d["climate_specs"] = json.loads(d["climate_specs"])
                except Exception:
                    pass
                rows.append(d)
            conn.close()
            self._send_json(rows)
            return

        # 5. Bookings
        if path == "/api/bookings":
            cur.execute("""
            SELECT b.*, p.name as product_name, v.name as vendor_name, v.location as vendor_location, v.sap_partner_id
            FROM bookings b
            JOIN products p ON b.batch_id = p.batch_id
            JOIN vendors v ON b.vendor_id = v.vendor_id
            ORDER BY b.created_at DESC
            """)
            rows = [dict(r) for r in cur.fetchall()]
            conn.close()
            self._send_json(rows)
            return

        # 6. Sensors
        if path == "/api/sensors":
            cur.execute("""
            SELECT s.*, p.name as assigned_product_name, p.status as batch_status 
            FROM sensors s
            LEFT JOIN products p ON s.batch_id = p.batch_id
            """)
            rows = [dict(r) for r in cur.fetchall()]
            conn.close()
            self._send_json(rows)
            return

        # 7. Readings Time-series
        if path == "/api/sensors/readings":
            batch_id = query.get("batch_id", [None])[0]
            limit = int(query.get("limit", [50])[0])
            if batch_id:
                cur.execute("SELECT * FROM readings WHERE batch_id = ? ORDER BY timestamp DESC LIMIT ?", (batch_id, limit))
            else:
                cur.execute("SELECT * FROM readings ORDER BY timestamp DESC LIMIT ?", (limit,))
            rows = [dict(r) for r in cur.fetchall()]
            rows.reverse()  # chronological order for charts
            conn.close()
            self._send_json(rows)
            return

        # 8. Alerts (STEPS 10-11)
        if path == "/api/alerts":
            status_filter = query.get("status", [None])[0]
            if status_filter:
                cur.execute("""
                SELECT a.*, p.name as product_name, p.status as batch_status 
                FROM alerts a
                JOIN products p ON a.batch_id = p.batch_id
                WHERE a.status = ?
                ORDER BY a.created_at DESC
                """, (status_filter,))
            else:
                cur.execute("""
                SELECT a.*, p.name as product_name, p.status as batch_status 
                FROM alerts a
                JOIN products p ON a.batch_id = p.batch_id
                ORDER BY a.created_at DESC
                """)
            rows = [dict(r) for r in cur.fetchall()]
            conn.close()
            self._send_json(rows)
            return

        # 9. Tamper-Proof Handoff Logs (STEPS 07-08)
        if path == "/api/handoff-logs":
            batch_id = query.get("batch_id", [None])[0]
            if batch_id:
                cur.execute("SELECT * FROM handoff_logs WHERE batch_id = ? ORDER BY timestamp ASC", (batch_id,))
            else:
                cur.execute("SELECT * FROM handoff_logs ORDER BY timestamp ASC")
            rows = [dict(r) for r in cur.fetchall()]
            conn.close()
            self._send_json(rows)
            return

        # 10. SAP Audit Logs (DIAGRAM 4)
        if path == "/api/sap/audit-logs":
            cur.execute("SELECT * FROM sap_audit_logs ORDER BY id DESC LIMIT 50" if False else "SELECT * FROM sap_audit_logs ORDER BY timestamp DESC LIMIT 50")
            rows = []
            for r in cur.fetchall():
                d = dict(r)
                try:
                    d["payload"] = json.loads(d["payload"])
                    d["response"] = json.loads(d["response"])
                except Exception:
                    pass
                rows.append(d)
            conn.close()
            self._send_json(rows)
            return

        # 11. STEP 12: Final Compliance & Quality Report
        if path.startswith("/api/reports/batch/"):
            batch_id = path.split("/api/reports/batch/")[1].split("/")[0]
            cur.execute("""
            SELECT p.*, c.name as company_name, c.email as company_email 
            FROM products p 
            JOIN companies c ON p.company_id = c.company_id 
            WHERE p.batch_id = ?
            """, (batch_id,))
            p_row = cur.fetchone()
            if not p_row:
                conn.close()
                self._send_json({"error": "Batch not found"}, 404)
                return

            batch = dict(p_row)
            try:
                batch["storage_spec"] = json.loads(batch["storage_spec"])
            except Exception:
                pass

            cur.execute("SELECT * FROM readings WHERE batch_id = ? ORDER BY timestamp ASC", (batch_id,))
            readings = [dict(r) for r in cur.fetchall()]

            cur.execute("SELECT * FROM handoff_logs WHERE batch_id = ? ORDER BY timestamp ASC", (batch_id,))
            handoffs = [dict(r) for r in cur.fetchall()]

            cur.execute("SELECT * FROM alerts WHERE batch_id = ? ORDER BY created_at ASC", (batch_id,))
            alerts = [dict(r) for r in cur.fetchall()]

            ai_eval = evaluate_sensor_telemetry(batch, readings)

            compliance_status = "CERTIFIED_PASS" if ai_eval["health_score"] >= 75.0 and not ai_eval["excursion_active"] else "CONDITIONAL_APPROVAL" if ai_eval["health_score"] >= 50.0 else "NON_COMPLIANT_REJECTED"

            report = {
                "report_id": f"REP-GDP-{batch_id}-{datetime.now(timezone.utc).strftime('%Y%m%d')}",
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "batch_id": batch_id,
                "product_name": batch["name"],
                "company_name": batch["company_name"],
                "sap_batch_id": batch.get("sap_batch_id"),
                "status": batch["status"],
                "compliance_status": compliance_status,
                "standards_verified": batch["storage_spec"].get("standards_ref"),
                "digital_twin_id": batch["storage_spec"].get("digital_twin_id"),
                "cumulative_exposure": {
                    "total_degree_minutes_heat": ai_eval["cumulative_heat_c_min"],
                    "total_degree_minutes_freeze": ai_eval["cumulative_freeze_c_min"],
                    "mean_kinetic_temperature": ai_eval["mkt"],
                    "mkt_threshold": ai_eval["mkt_threshold"],
                    "overall_health_score": ai_eval["health_score"],
                    "total_telemetry_points": len(readings)
                },
                "custody_chain": handoffs,
                "alert_audit_trail": alerts,
                "sign_off": {
                    "auditor_role": "Certified GDP Compliance Officer / SAP S/4HANA QM Lead",
                    "verification_hash": generate_hash(f"{batch_id}:{compliance_status}:{ai_eval['health_score']}"),
                    "recommendation": "Batch approved for commercial release and patient administration" if compliance_status == "CERTIFIED_PASS" else "Requires technical review by Qualified Person (QP) before release"
                }
            }
            conn.close()
            self._send_json(report)
            return

        conn.close()
        self._send_json({"error": "Unknown API endpoint"}, 404)

    def handle_api_post(self, path: str):
        body = self._read_body_json()
        conn = get_connection()
        cur = conn.cursor()

        # STEP 03: On-the-fly AI Storage Analysis
        if path == "/api/ai/storage-analysis":
            product_name = body.get("product_name", "Novel Biologic Injection")
            category = body.get("category", "Pharma Biologic")
            notes = body.get("notes", "")
            spec = analyze_product_storage_requirements(product_name, category, notes)
            conn.close()
            self._send_json(spec)
            return

        # STEPS 01 TO 03 & DIAGRAM 4: Register Batch with SAP Integration
        if path == "/api/products":
            company_id = body.get("company_id", "CMP-IN-101")
            name = body.get("name", "Novel Biopharmaceutical Formulation")
            quantity = int(body.get("quantity", 10000))
            unit = body.get("unit", "vials")
            mfg_date = body.get("mfg_date", datetime.now().strftime("%Y-%m-%d"))
            category = body.get("category", "Standard Cold Chain Biopharmaceuticals")

            # 1. Run AI Storage Analysis if not provided
            storage_spec = body.get("storage_spec")
            if not storage_spec:
                storage_spec = analyze_product_storage_requirements(name, category)

            # Generate batch ID
            import random
            batch_id = body.get("batch_id") or f"BAT-IN-{random.randint(1000, 9999)}"

            # 2. Trigger SAP S/4HANA OData Registration (DIAGRAM 4)
            sap_res = sap_suite.register_batch_in_s4hana(
                batch_id=batch_id,
                product_name=name,
                quantity=quantity,
                mfg_date=mfg_date,
                storage_spec=storage_spec
            )

            now_iso = datetime.now(timezone.utc).isoformat()
            cur.execute("""
            INSERT INTO products (batch_id, company_id, name, quantity, unit, mfg_date, storage_spec, status, previous_status, sap_batch_id, sap_status, current_location, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                batch_id,
                company_id,
                name,
                quantity,
                unit,
                mfg_date,
                json.dumps(storage_spec),
                "Registered",
                "Registered",
                sap_res["sap_batch_id"],
                "SYNCED_S4HANA",
                "Manufacturing Facility Packaging Bay",
                now_iso
            ))

            # Automatically assign and link an IoT Sensor
            sensor_id = f"SNS-IOT-{batch_id[-4:]}"
            cur.execute("""
            INSERT INTO sensors (sensor_id, type, location, batch_id, battery_pct, status, last_seen)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                sensor_id,
                "Multi-Sensor (Temp/Humidity/Light/Pressure)",
                "Factory Staging Pallet",
                batch_id,
                100,
                "ONLINE",
                now_iso
            ))

            # Initial baseline reading (at perfect midpoint of safe temp)
            target_t = round((storage_spec.get("temp_min", 2.0) + storage_spec.get("temp_max", 8.0)) / 2.0, 1)
            target_h = round((storage_spec.get("humidity_min", 40.0) + storage_spec.get("humidity_max", 60.0)) / 2.0, 1)
            reading_id = f"RDG-{random.randint(10000, 99999)}"
            cur.execute("""
            INSERT INTO readings (reading_id, sensor_id, booking_id, batch_id, temp_value, humidity_value, light_value, pressure_value, timestamp)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                reading_id,
                sensor_id,
                None,
                batch_id,
                target_t,
                target_h,
                20.0,
                101.3,
                now_iso
            ))

            # Create first tamper-proof custody log
            log_id = f"HL-{random.randint(1000, 9999)}"
            cur.execute("""
            INSERT INTO handoff_logs (log_id, batch_id, stage, location, custodian, timestamp, hash, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                log_id,
                batch_id,
                "Batch Registration & Digital Twin Activation",
                "Factory Packaging Bay",
                "System Automated Compliance Agent",
                now_iso,
                generate_hash(f"{batch_id}:REGISTRATION:DIGITAL_TWIN"),
                f"Digital Twin {storage_spec.get('digital_twin_id')} linked with SAP Batch {sap_res['sap_batch_id']}. Baseline reading 24/7 telemetry active."
            ))

            conn.commit()
            conn.close()

            self._send_json({
                "success": True,
                "batch_id": batch_id,
                "sap_batch_id": sap_res["sap_batch_id"],
                "sap_doc_num": sap_res["sap_doc_num"],
                "status": "Registered",
                "storage_spec": storage_spec,
                "sap_handshake": sap_res["handshake_log"]
            }, 201)
            return

        # STEPS 04 TO 06: Smart Warehouse Matching & Booking
        if path == "/api/vendors/match":
            batch_id = body.get("batch_id")
            cur.execute("SELECT * FROM products WHERE batch_id = ?", (batch_id,))
            p_row = cur.fetchone()
            if not p_row:
                conn.close()
                self._send_json({"error": "Batch not found"}, 404)
                return

            batch_data = dict(p_row)
            spec = json.loads(batch_data["storage_spec"]) if isinstance(batch_data["storage_spec"], str) else batch_data["storage_spec"]
            t_min = float(spec.get("temp_min", 2.0))
            t_max = float(spec.get("temp_max", 8.0))

            # STEPS 04 TO 06: Smart Warehouse Matching & Address-Based Allocation
            client_address = body.get("client_address")
            allocation_target = body.get("allocation_target", "destination")  # 'destination' or 'origin'

            # If client_address not provided, use batch destination or origin address
            if not client_address:
                if allocation_target == "origin":
                    client_address = batch_data.get("origin_address") or "Genome Valley, Hyderabad"
                else:
                    client_address = batch_data.get("destination_address") or "AIIMS Hospital, New Delhi"

            # Resolve coordinates for client address in India
            client_coords = resolve_india_address_coordinates(client_address)
            c_lat = float(body.get("client_lat", client_coords["lat"]))
            c_lon = float(body.get("client_lon", client_coords["lon"]))

            cur.execute("SELECT * FROM vendors")
            all_vendors = [dict(v) for v in cur.fetchall()]
            scored_vendors = []
            for v in all_vendors:
                v_specs = json.loads(v["climate_specs"]) if isinstance(v["climate_specs"], str) else v["climate_specs"]
                v["climate_specs"] = v_specs
                
                # 1. Compute Great-Circle / Highway Distance in km
                v_lat = float(v.get("lat", 20.0))
                v_lon = float(v.get("lon", 78.0))
                dist_km = calculate_haversine_distance_km(c_lat, c_lon, v_lat, v_lon)
                v["distance_km"] = dist_km
                v["transit_time_est"] = estimate_india_transit_time(dist_km)

                # Corridor designation
                if dist_km <= 45.0:
                    corridor = "Intra-Metro Last-Mile Zone"
                elif "delhi" in v["city"].lower() or "delhi" in client_address.lower():
                    corridor = "NH-44 North-South Highway"
                elif "mumbai" in v["city"].lower() or "pune" in v["city"].lower():
                    corridor = "Mumbai-Pune Expressway Corridor"
                elif "bengaluru" in v["city"].lower() or "chennai" in v["city"].lower():
                    corridor = "NH-48 Golden Quadrilateral Corridor"
                else:
                    corridor = "National Logistics Multi-Modal Corridor"
                v["corridor_name"] = corridor

                # 2. Climate Capability Matching
                trange_str = v_specs.get("temp_range", "")
                is_climate_match = False
                climate_score = 90.0
                if t_max <= -20.0:
                    if "-80" in trange_str or "-20" in trange_str:
                        is_climate_match = True
                        climate_score = 99.0
                elif t_max <= 8.0:
                    if "8°C" in trange_str or "Cold" in trange_str or "-25°C to +8°C" in trange_str or "-80°C to +25°C" in trange_str:
                        is_climate_match = True
                        climate_score = 98.0
                elif t_min >= 15.0:
                    if "15°C to 25°C" in trange_str or "25°C" in trange_str:
                        is_climate_match = True
                        climate_score = 96.0
                else:
                    is_climate_match = True

                # 3. Proximity Scoring (Exponential decay: closer is vastly better for reducing cumulative thermal risk)
                if dist_km <= 35.0:
                    proximity_score = 100.0
                elif dist_km <= 150.0:
                    proximity_score = max(75.0, 98.0 - (dist_km - 35.0) * 0.15)
                elif dist_km <= 600.0:
                    proximity_score = max(55.0, 80.0 - (dist_km - 150.0) * 0.05)
                else:
                    proximity_score = max(30.0, 55.0 - (dist_km - 600.0) * 0.02)
                v["proximity_score"] = round(proximity_score, 1)

                # 4. Capacity Score
                avail = v.get("available_slots", 100)
                cap_score = min(100.0, 70.0 + (avail / 20.0))

                # 5. Composite Score = 40% Climate + 40% Proximity (Address) + 20% Capacity
                composite = (climate_score * 0.40) + (proximity_score * 0.40) + (cap_score * 0.20)
                v["compatibility_score"] = round(composite, 1)
                v["is_recommended"] = is_climate_match and avail >= 10 and proximity_score >= 50.0
                scored_vendors.append(v)

            # Sort primarily by proximity if climate compliant
            scored_vendors.sort(key=lambda x: (x["is_recommended"], -x["distance_km"]), reverse=True)
            conn.close()
            self._send_json({
                "batch_id": batch_id,
                "client_address": client_address,
                "client_coordinates": {"lat": c_lat, "lon": c_lon, "resolved_name": client_coords.get("name")},
                "allocation_target": allocation_target,
                "recommendations": scored_vendors
            })
            return

        # STEP 06: Confirmed Booking (locks compliant storage)
        if path == "/api/bookings":
            batch_id = body.get("batch_id")
            vendor_id = body.get("vendor_id")
            distance_km = float(body.get("distance_km", 0.0))
            start_date = body.get("start_date", datetime.now().strftime("%Y-%m-%d"))
            end_date = body.get("end_date", (datetime.now() + timedelta(days=14)).strftime("%Y-%m-%d"))

            cur.execute("SELECT * FROM vendors WHERE vendor_id = ?", (vendor_id,))
            v_row = cur.fetchone()
            if not v_row:
                conn.close()
                self._send_json({"error": "Vendor not found"}, 404)
                return

            vendor = dict(v_row)

            # Book with SAP EWM
            sap_book = sap_suite.book_vendor_storage_ewm(
                batch_id=batch_id,
                vendor_id=vendor_id,
                vendor_sap_bp=vendor["sap_partner_id"],
                start_date=start_date,
                end_date=end_date
            )

            booking_id = sap_book["booking_id"]
            now_iso = datetime.now(timezone.utc).isoformat()

            cur.execute("""
            INSERT INTO bookings (booking_id, batch_id, vendor_id, status, start_date, end_date, sap_ewm_bin, distance_km, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                booking_id,
                batch_id,
                vendor_id,
                "CONFIRMED",
                start_date,
                end_date,
                sap_book["sap_ewm_bin"],
                distance_km,
                now_iso
            ))

            # Update batch lifecycle status to 'Booked' (DIAGRAM 6)
            cur.execute("""
            UPDATE products 
            SET status = 'Booked', previous_status = 'Registered', current_location = ?
            WHERE batch_id = ?
            """, (f"Staged for transit to {vendor['name']}", batch_id))

            # Add custody log
            log_id = f"HL-{random.randint(1000, 9999)}"
            cur.execute("""
            INSERT INTO handoff_logs (log_id, batch_id, stage, location, custodian, timestamp, hash, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                log_id,
                batch_id,
                "Warehouse Space Confirmed",
                vendor["location"],
                f"SAP EWM Automated Lock ({vendor['sap_partner_id']})",
                now_iso,
                generate_hash(f"{batch_id}:BOOKING:{booking_id}"),
                f"Compliant storage locked at {vendor['name']}. SAP EWM Bin {sap_book['sap_ewm_bin']} allocated."
            ))

            conn.commit()
            conn.close()
            self._send_json({
                "success": True,
                "booking_id": booking_id,
                "status": "Booked",
                "sap_ewm_bin": sap_book["sap_ewm_bin"],
                "sap_partner_id": vendor["sap_partner_id"]
            }, 201)
            return

        # DIAGRAM 3: Sensor Ingestion Gateway (MQTT / HTTPS)
        if path == "/api/sensors/telemetry":
            batch_id = body.get("batch_id")
            sensor_id = body.get("sensor_id")
            temp = float(body.get("temp_value", 4.0))
            humidity = float(body.get("humidity_value", 50.0))
            light = float(body.get("light_value", 20.0))
            pressure = float(body.get("pressure_value", 101.3))
            now_iso = datetime.now(timezone.utc).isoformat()

            import random
            reading_id = f"RDG-{random.randint(10000, 99999)}"

            # Find active booking if any
            cur.execute("SELECT booking_id FROM bookings WHERE batch_id = ? ORDER BY created_at DESC LIMIT 1", (batch_id,))
            bk_row = cur.fetchone()
            booking_id = bk_row[0] if bk_row else None

            # Insert reading
            cur.execute("""
            INSERT INTO readings (reading_id, sensor_id, booking_id, batch_id, temp_value, humidity_value, light_value, pressure_value, timestamp)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                reading_id,
                sensor_id or "SNS-GATEWAY",
                booking_id,
                batch_id,
                temp,
                humidity,
                light,
                pressure,
                now_iso
            ))

            # Fetch batch & historical readings for AI Risk Model evaluation
            cur.execute("SELECT * FROM products WHERE batch_id = ?", (batch_id,))
            p_row = cur.fetchone()
            if not p_row:
                conn.commit()
                conn.close()
                self._send_json({"error": "Batch not found"}, 404)
                return

            batch_data = dict(p_row)
            cur.execute("SELECT * FROM readings WHERE batch_id = ? ORDER BY timestamp ASC", (batch_id,))
            readings = [dict(r) for r in cur.fetchall()]

            # AI Risk Model & Cumulative Exposure Evaluation (DIAGRAM 3 & STEPS 9-11)
            ai_eval = evaluate_sensor_telemetry(batch_data, readings)

            alert_generated = None
            current_status = batch_data["status"]
            prev_status = batch_data.get("previous_status") or "In transit"

            # Check if condition warrants "At risk" (DIAGRAM 6)
            if ai_eval["status_flag"] == "AT_RISK" and current_status != "At risk":
                # Transition batch status to At Risk, remembering previous status
                cur.execute("""
                UPDATE products 
                SET status = 'At risk', previous_status = ? 
                WHERE batch_id = ?
                """, (current_status, batch_id))

                # Generate Alert (DIAGRAM 3 Step 10 & 11)
                alert_id = f"ALT-{random.randint(9000, 9999)}"
                cur.execute("""
                INSERT INTO alerts (alert_id, batch_id, reading_id, severity, action, reason, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, 'ACTIVE', ?)
                """, (
                    alert_id,
                    batch_id,
                    reading_id,
                    ai_eval["severity"],
                    ai_eval["recommended_action"] or "Verify climate controls immediately.",
                    ai_eval["reason"] or f"Environmental parameter breach: Temp {temp}°C.",
                    now_iso
                ))
                alert_generated = alert_id

                # Trigger SAP Quality Notification
                sap_suite.trigger_sap_quality_notification(batch_id, alert_id, ai_eval["reason"] or f"Excursion {temp}°C")

            elif current_status == "At risk" and ai_eval["can_recover"]:
                # DIAGRAM 6 rule: "The batch returns to its earlier status once conditions recover."
                return_to = prev_status if prev_status != "At risk" else "In storage"
                cur.execute("""
                UPDATE products 
                SET status = ?, previous_status = 'At risk' 
                WHERE batch_id = ?
                """, (return_to, batch_id))

                # Auto-resolve active alerts for this batch
                cur.execute("""
                UPDATE alerts 
                SET status = 'RESOLVED', resolved_at = ? 
                WHERE batch_id = ? AND status = 'ACTIVE'
                """, (now_iso, batch_id))

            conn.commit()
            conn.close()

            self._send_json({
                "success": True,
                "reading_id": reading_id,
                "batch_id": batch_id,
                "ai_evaluation": ai_eval,
                "alert_generated": alert_generated,
                "current_batch_status": "At risk" if ai_eval["status_flag"] == "AT_RISK" else batch_data["status"]
            })
            return

        # Live Interactive Telemetry Simulator Action
        if path == "/api/simulate/reading":
            batch_id = body.get("batch_id", "BAT-IN-VAX01")
            scenario = body.get("scenario", "normal")  # normal, heat_spike, freeze_spike, humidity_breach, recover

            cur.execute("SELECT * FROM products WHERE batch_id = ?", (batch_id,))
            p_row = cur.fetchone()
            if not p_row:
                conn.close()
                self._send_json({"error": "Batch not found"}, 404)
                return

            batch_data = dict(p_row)
            spec = json.loads(batch_data["storage_spec"]) if isinstance(batch_data["storage_spec"], str) else batch_data["storage_spec"]
            t_min = float(spec.get("temp_min", 2.0))
            t_max = float(spec.get("temp_max", 8.0))

            import random
            if scenario == "heat_spike":
                temp = round(t_max + random.uniform(1.8, 3.5), 1)
                humidity = round(float(spec.get("humidity_max", 60.0)) + random.uniform(5.0, 15.0), 1)
                light = 85.0
            elif scenario == "freeze_spike":
                temp = round(t_min - random.uniform(1.5, 3.0), 1)
                humidity = 40.0
                light = 20.0
            elif scenario == "humidity_breach":
                temp = round((t_min + t_max) / 2.0, 1)
                humidity = round(float(spec.get("humidity_max", 65.0)) + 18.0, 1)
                light = 20.0
            elif scenario == "recover":
                temp = round((t_min + t_max) / 2.0, 1)
                humidity = round((float(spec.get("humidity_min", 40.0)) + float(spec.get("humidity_max", 60.0))) / 2.0, 1)
                light = 15.0
            else:  # normal
                temp = round((t_min + t_max) / 2.0 + random.uniform(-0.4, 0.4), 1)
                humidity = round(50.0 + random.uniform(-2.0, 2.0), 1)
                light = 15.0

            pressure = 101.3
            now_iso = datetime.now(timezone.utc).isoformat()
            reading_id = f"RDG-{random.randint(10000, 99999)}"

            # Insert reading
            cur.execute("""
            INSERT INTO readings (reading_id, sensor_id, booking_id, batch_id, temp_value, humidity_value, light_value, pressure_value, timestamp)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                reading_id,
                "SNS-IOT-SIM",
                None,
                batch_id,
                temp,
                humidity,
                light,
                pressure,
                now_iso
            ))

            # Re-evaluate
            cur.execute("SELECT * FROM readings WHERE batch_id = ? ORDER BY timestamp ASC", (batch_id,))
            readings = [dict(r) for r in cur.fetchall()]
            ai_eval = evaluate_sensor_telemetry(batch_data, readings)

            curr_status = batch_data["status"]
            prev_status = batch_data.get("previous_status") or "In transit"

            if ai_eval["status_flag"] == "AT_RISK" and curr_status != "At risk":
                cur.execute("UPDATE products SET status = 'At risk', previous_status = ? WHERE batch_id = ?", (curr_status, batch_id))
                alert_id = f"ALT-{random.randint(9000, 9999)}"
                cur.execute("""
                INSERT INTO alerts (alert_id, batch_id, reading_id, severity, action, reason, status, created_at)
                VALUES (?, ?, ?, ?, ?, ?, 'ACTIVE', ?)
                """, (
                    alert_id,
                    batch_id,
                    reading_id,
                    ai_eval["severity"],
                    ai_eval["recommended_action"],
                    ai_eval["reason"],
                    now_iso
                ))
            elif scenario == "recover" and curr_status == "At risk":
                # Recover according to Diagram 6
                return_to = prev_status if prev_status != "At risk" else "In transit"
                cur.execute("UPDATE products SET status = ?, previous_status = 'At risk' WHERE batch_id = ?", (return_to, batch_id))
                cur.execute("UPDATE alerts SET status = 'RESOLVED', resolved_at = ? WHERE batch_id = ? AND status = 'ACTIVE'", (now_iso, batch_id))

            conn.commit()
            conn.close()

            self._send_json({
                "success": True,
                "reading_id": reading_id,
                "scenario": scenario,
                "reading": {"temp": temp, "humidity": humidity, "light": light, "pressure": pressure, "timestamp": now_iso},
                "ai_eval": ai_eval
            })
            return

        # STEP 11: Execute Corrective Action / Resolve Alert
        if path.startswith("/api/alerts/") and path.endswith("/resolve"):
            alert_id = path.split("/api/alerts/")[1].split("/resolve")[0]
            cur.execute("SELECT * FROM alerts WHERE alert_id = ?", (alert_id,))
            a_row = cur.fetchone()
            if not a_row:
                conn.close()
                self._send_json({"error": "Alert not found"}, 404)
                return

            alert = dict(a_row)
            batch_id = alert["batch_id"]
            now_iso = datetime.now(timezone.utc).isoformat()

            # Mark alert resolved
            cur.execute("UPDATE alerts SET status = 'RESOLVED', resolved_at = ? WHERE alert_id = ?", (now_iso, alert_id))

            # Fetch product
            cur.execute("SELECT * FROM products WHERE batch_id = ?", (batch_id,))
            p_row = cur.fetchone()
            batch = dict(p_row)

            # Insert corrective action recovery reading
            spec = json.loads(batch["storage_spec"]) if isinstance(batch["storage_spec"], str) else batch["storage_spec"]
            rec_temp = round((float(spec.get("temp_min", 2.0)) + float(spec.get("temp_max", 8.0))) / 2.0, 1)
            rec_hum = round((float(spec.get("humidity_min", 35.0)) + float(spec.get("humidity_max", 60.0))) / 2.0, 1)

            reading_id = f"RDG-{random.randint(10000, 99999)}"
            cur.execute("""
            INSERT INTO readings (reading_id, sensor_id, booking_id, batch_id, temp_value, humidity_value, light_value, pressure_value, timestamp)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                reading_id,
                "SNS-IOT-RECOVERY",
                None,
                batch_id,
                rec_temp,
                rec_hum,
                15.0,
                101.3,
                now_iso
            ))

            # DIAGRAM 6: Return batch to earlier status once conditions recover!
            prev_status = batch.get("previous_status") or "In storage"
            target_status = prev_status if prev_status != "At risk" else "In storage"
            cur.execute("UPDATE products SET status = ?, previous_status = 'At risk' WHERE batch_id = ?", (target_status, batch_id))

            # Add custody log for corrective action
            log_id = f"HL-{random.randint(1000, 9999)}"
            cur.execute("""
            INSERT INTO handoff_logs (log_id, batch_id, stage, location, custodian, timestamp, hash, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                log_id,
                batch_id,
                "Corrective Action Executed",
                batch.get("current_location", "Transit Facility"),
                "Ambiance Incident Response & Warehouse Lead",
                now_iso,
                generate_hash(f"{batch_id}:CORRECTIVE_ACTION:{alert_id}"),
                f"Corrective action verified: {alert['action']}. Temperature returned to nominal {rec_temp}°C. Batch status restored to {target_status}."
            ))

            conn.commit()
            conn.close()

            self._send_json({
                "success": True,
                "alert_id": alert_id,
                "new_batch_status": target_status,
                "restored_temperature": rec_temp,
                "message": f"Corrective action executed successfully. Batch returned to '{target_status}'."
            })
            return

        # Advance Lifecycle Status manually (e.g., In transit -> In storage -> Delivered)
        if path.startswith("/api/products/") and path.endswith("/status"):
            batch_id = path.split("/api/products/")[1].split("/status")[0]
            new_status = body.get("status")
            if new_status not in ["Registered", "Booked", "In transit", "In storage", "At risk", "Delivered"]:
                conn.close()
                self._send_json({"error": "Invalid status according to Diagram 6 lifecycle"}, 400)
                return

            cur.execute("SELECT status FROM products WHERE batch_id = ?", (batch_id,))
            p = cur.fetchone()
            if not p:
                conn.close()
                self._send_json({"error": "Batch not found"}, 404)
                return

            old_status = p[0]
            cur.execute("UPDATE products SET status = ?, previous_status = ? WHERE batch_id = ?", (new_status, old_status, batch_id))

            # If moving to delivered, add final handoff log
            now_iso = datetime.now(timezone.utc).isoformat()
            if new_status == "Delivered":
                log_id = f"HL-{random.randint(1000, 9999)}"
                cur.execute("""
                INSERT INTO handoff_logs (log_id, batch_id, stage, location, custodian, timestamp, hash, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    log_id,
                    batch_id,
                    "Delivered - Final Doorstep",
                    "Receiving Clinic / Client Facility",
                    "Receiving Pharmacist / Inbound Quality Inspector",
                    now_iso,
                    generate_hash(f"{batch_id}:DELIVERED_FINAL"),
                    "Batch verified intact. Cumulative exposure and GDP custody certificate signed."
                ))

            conn.commit()
            conn.close()
            self._send_json({"success": True, "batch_id": batch_id, "new_status": new_status, "previous_status": old_status})
            return

        conn.close()
        self._send_json({"error": "Unknown POST route"}, 404)


class ReusableTCPServer(socketserver.TCPServer):
    allow_reuse_address = True

def run_server():
    init_db()
    server_address = (HOST, PORT)
    display_host = "localhost" if HOST in ("127.0.0.1", "0.0.0.0") else HOST
    print(f"============================================================", flush=True)
    print(f"  AMBIANCE - Protecting What Matters Most", flush=True)
    print(f"  Reference Prototype Server Running at:", flush=True)
    print(f"  👉 http://{display_host}:{PORT} (bind {HOST}:{PORT})", flush=True)
    print(f"  👉 REST API Endpoints at http://{display_host}:{PORT}/api/", flush=True)
    print(f"============================================================", flush=True)
    with ReusableTCPServer(server_address, AmbianceApiHandler) as httpd:
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nShutting down Ambiance Prototype Server...", flush=True)
            httpd.shutdown()

if __name__ == "__main__":
    run_server()
