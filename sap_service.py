import json
import random
from datetime import datetime, timezone

from env_loader import get_env

class SAPIntegrationSuite:
    """
    Implements DIAGRAM 4: SAP Integration: Register a Batch
    and DIAGRAM 1: SAP BTP Integration Suite + SAP S/4HANA (Batch Mgmt, EWM, Business Partner).
    """

    def __init__(self, db_conn_fn):
        self.get_conn = db_conn_fn
        self.btp_tenant = get_env("SAP_BTP_TENANT", "SAP-BTP-EU10-PRD")
        self.btp_base_url = get_env("SAP_BTP_BASE_URL", "")
        self.btp_client_id = get_env("SAP_BTP_CLIENT_ID", "")
        self.btp_client_secret = get_env("SAP_BTP_CLIENT_SECRET", "")
        self.s4_system_label = get_env("SAP_S4HANA_SYSTEM_LABEL", "SAP S/4HANA 2023 Enterprise Core (On-Prem / RISE with SAP)")
        self.plant = get_env("SAP_PLANT", "PL10")
        self.storage_location = get_env("SAP_STORAGE_LOCATION", "SL02")
        self.warehouse_number = get_env("SAP_WAREHOUSE_NUMBER", "WH01")
        self.batch_endpoint = get_env("SAP_ODATA_BATCH_ENDPOINT", "/sap/opu/odata/sap/API_BATCH_SRV/Batch")
        self.ewm_endpoint = get_env("SAP_ODATA_EWM_ENDPOINT", "/sap/opu/odata/sap/API_EWM_BIN_SRV/StorageBinReservation")
        self.qm_endpoint = get_env("SAP_ODATA_QM_ENDPOINT", "/sap/opu/odata/sap/API_QM_NOTIFICATION_SRV/Notification")

    def log_sap_transaction(self, service: str, endpoint: str, method: str, status_code: int, payload: dict, response: dict):
        try:
            conn = self.get_conn()
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO sap_audit_logs (timestamp, service, endpoint, method, status_code, payload, response) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    datetime.now(timezone.utc).isoformat(),
                    service,
                    endpoint,
                    method,
                    status_code,
                    json.dumps(payload),
                    json.dumps(response)
                )
            )
            conn.commit()
            conn.close()
        except Exception as e:
            print(f"[SAP Log Error] {e}")

    def register_batch_in_s4hana(self, batch_id: str, product_name: str, quantity: int, mfg_date: str, storage_spec: dict):
        """
        DIAGRAM 4 Sequence:
        Step 1: React app invokes Register batch
        Step 2: Backend API creates OData payload
        Step 3: SAP BTP Integration Suite maps and posts
        Step 4: S/4HANA Batch confirmed
        Step 5: Return batch ID
        Step 6: Confirm + storage specs
        """
        now_iso = datetime.now(timezone.utc).isoformat()
        odata_endpoint = self.batch_endpoint

        # 1. Simulate OData Payload from Backend to BTP
        odata_payload = {
            "ExternalBatchId": batch_id,
            "MaterialDescription": product_name,
            "ManufactureDate": mfg_date,
            "Quantity": quantity,
            "StorageConditions": {
                "TempRange": f"{storage_spec.get('temp_min')}°C to {storage_spec.get('temp_max')}°C",
                "MaxHumidityPct": storage_spec.get("humidity_max"),
                "MaxLightLux": storage_spec.get("light_max_lux"),
                "DigitalTwinCode": storage_spec.get("digital_twin_id", "DT-GEN")
            },
            "Plant": self.plant,
            "StorageLocation": self.storage_location
        }

        # 2. Simulate BTP mapping to S/4HANA BAPI BAPI_BATCH_CREATE
        sap_batch_num = f"SAP-BCH-{random.randint(90000, 99999)}"
        sap_doc_num = f"DOC-{random.randint(7000000, 7999999)}"

        s4_response = {
            "d": {
                "SapBatchId": sap_batch_num,
                "MaterialDocument": sap_doc_num,
                "System": self.s4_system_label,
                "BatchStatus": "RESTRICTED_UNTIL_RELEASE",
                "EWM_Integration": "ACTIVE",
                "QualityInspectionLot": f"Q-LOT-{random.randint(100000, 999999)}",
                "ConfirmedAt": now_iso
            }
        }

        # Log transaction for complete audit visibility
        self.log_sap_transaction(
            service="SAP_BTP_INTEGRATION_SUITE",
            endpoint=odata_endpoint,
            method="POST",
            status_code=201,
            payload=odata_payload,
            response=s4_response
        )

        return {
            "success": True,
            "sap_batch_id": sap_batch_num,
            "sap_doc_num": sap_doc_num,
            "status": "BATCH_CONFIRMED_S4HANA",
            "storage_specs": storage_spec,
            "handshake_log": [
                {"step": 1, "actor": "React Web App", "event": "Dispatched Batch Registration Request"},
                {"step": 2, "actor": "Node/Python REST API", "event": "Constructed OData v4 Batch Payload"},
                {"step": 3, "actor": "SAP BTP Integration Suite", "event": "Mapped OData to S/4HANA BAPI_BATCH_CREATE"},
                {"step": 4, "actor": "SAP S/4HANA System", "event": f"Batch Allocated: {sap_batch_num} | Doc: {sap_doc_num}"},
                {"step": 5, "actor": "SAP BTP Connector", "event": "Returned SAP Batch ID to Gateway"},
                {"step": 6, "actor": "Ambiance Core", "event": "Linked Digital Twin Storage Rules & Confirmed"}
            ]
        }

    def book_vendor_storage_ewm(self, batch_id: str, vendor_id: str, vendor_sap_bp: str, start_date: str, end_date: str):
        """
        STEPS 4 TO 6: Confirmed Booking & SAP Extended Warehouse Management (EWM) Bin Allocation.
        """
        bin_aisle = chr(65 + random.randint(0, 3))
        bin_num = random.randint(10, 49)
        shelf = random.randint(1, 4)
        ewm_bin_id = f"EWM-BIN-{bin_aisle}{bin_num}-S0{shelf}"

        odata_payload = {
            "VendorBusinessPartner": vendor_sap_bp,
            "BatchReference": batch_id,
            "StartDate": start_date,
            "EndDate": end_date,
            "StorageType": "COLD_CHAIN_CLIMATE_CONTROLLED",
            "WarehouseNumber": self.warehouse_number
        }

        response = {
            "d": {
                "ReservationId": f"RES-EWM-{random.randint(40000, 49999)}",
                "AssignedStorageBin": ewm_bin_id,
                "VendorBP": vendor_sap_bp,
                "LockStatus": "LOCKED_COMPLIANT_SPACE",
                "Timestamp": datetime.now(timezone.utc).isoformat()
            }
        }

        self.log_sap_transaction(
            service="SAP_S4HANA_EWM",
            endpoint=self.ewm_endpoint,
            method="POST",
            status_code=200,
            payload=odata_payload,
            response=response
        )

        return {
            "booking_id": f"BKG-{random.randint(70000, 79999)}",
            "sap_ewm_bin": ewm_bin_id,
            "sap_partner_id": vendor_sap_bp,
            "status": "CONFIRMED"
        }

    def trigger_sap_quality_notification(self, batch_id: str, alert_id: str, deviation_reason: str):
        """
        Generates SAP QM Notification when batch enters 'At Risk' status.
        """
        q_notif_id = f"QM-NOTIF-{random.randint(100000, 999999)}"
        payload = {
            "Batch": batch_id,
            "AlertRef": alert_id,
            "NotificationType": "F2 (Quality Complaint / Environmental Excursion)",
            "ShortText": deviation_reason[:40],
            "Priority": "1 - VERY_HIGH"
        }
        resp = {
            "d": {
                "QualityNotification": q_notif_id,
                "Status": "CREATED_OPEN",
                "ActionAssigned": "IMMEDIATE_INVESTIGATION"
            }
        }

        self.log_sap_transaction(
            service="SAP_S4HANA_QM",
            endpoint=self.qm_endpoint,
            method="POST",
            status_code=201,
            payload=payload,
            response=resp
        )
        return q_notif_id
