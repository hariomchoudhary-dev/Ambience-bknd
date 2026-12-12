import math
import json
from datetime import datetime, timezone

# Standard gas constant R and default activation energy for pharma stability (USP <1150>)
R_GAS_CONST = 0.008314472  # kJ/(mol * K)
DEFAULT_ACTIVATION_ENERGY = 83.144  # kJ/mol

import re

# Comprehensive Indian Logistics Hubs, Metros, Tier-1/2 Cities & Pharma Corridors Coordinates
INDIA_MAJOR_CITIES = {
    # Telangana & Andhra Pradesh
    "hyderabad": {"name": "Hyderabad Bio-Corridor", "state": "Telangana", "lat": 17.3850, "lon": 78.4867},
    "genome valley": {"name": "Hyderabad (Genome Valley)", "state": "Telangana", "lat": 17.6520, "lon": 78.5830},
    "shamirpet": {"name": "Hyderabad (Shamirpet)", "state": "Telangana", "lat": 17.6520, "lon": 78.5830},
    "secunderabad": {"name": "Secunderabad", "state": "Telangana", "lat": 17.4399, "lon": 78.4983},
    "visakhapatnam": {"name": "Visakhapatnam (Pharma City)", "state": "Andhra Pradesh", "lat": 17.6868, "lon": 83.2185},
    "vizag": {"name": "Visakhapatnam (Vizag)", "state": "Andhra Pradesh", "lat": 17.6868, "lon": 83.2185},
    "vijayawada": {"name": "Vijayawada Logistics Hub", "state": "Andhra Pradesh", "lat": 16.5062, "lon": 80.6480},
    "tirupati": {"name": "Tirupati Bio-Cluster", "state": "Andhra Pradesh", "lat": 13.6288, "lon": 79.4192},
    
    # Karnataka
    "bengaluru": {"name": "Bengaluru Tech & Bio Corridor", "state": "Karnataka", "lat": 12.9716, "lon": 77.5946},
    "bangalore": {"name": "Bengaluru Tech & Bio Corridor", "state": "Karnataka", "lat": 12.9716, "lon": 77.5946},
    "electronic city": {"name": "Bengaluru (Electronic City)", "state": "Karnataka", "lat": 12.8450, "lon": 77.6600},
    "whitefield": {"name": "Bengaluru (Whitefield)", "state": "Karnataka", "lat": 12.9698, "lon": 77.7499},
    "hoskote": {"name": "Bengaluru (Hoskote Bio Park)", "state": "Karnataka", "lat": 13.0699, "lon": 77.7980},
    "mysuru": {"name": "Mysuru Industrial Area", "state": "Karnataka", "lat": 12.2958, "lon": 76.6394},
    "mysore": {"name": "Mysuru Industrial Area", "state": "Karnataka", "lat": 12.2958, "lon": 76.6394},
    "mangaluru": {"name": "Mangaluru Port Hub", "state": "Karnataka", "lat": 12.9141, "lon": 74.8560},
    "mangalore": {"name": "Mangaluru Port Hub", "state": "Karnataka", "lat": 12.9141, "lon": 74.8560},
    
    # Maharashtra
    "mumbai": {"name": "Mumbai Metro Area", "state": "Maharashtra", "lat": 19.0760, "lon": 72.8777},
    "navi mumbai": {"name": "Navi Mumbai (JNPT Gateway)", "state": "Maharashtra", "lat": 19.0430, "lon": 73.1040},
    "taloja": {"name": "Navi Mumbai (Taloja MIDC)", "state": "Maharashtra", "lat": 19.0430, "lon": 73.1040},
    "thane": {"name": "Thane Industrial Hub", "state": "Maharashtra", "lat": 19.2183, "lon": 72.9781},
    "pune": {"name": "Pune BioPharma Corridor", "state": "Maharashtra", "lat": 18.5204, "lon": 73.8567},
    "chakan": {"name": "Pune (Chakan MIDC)", "state": "Maharashtra", "lat": 18.7606, "lon": 73.8567},
    "nagpur": {"name": "Nagpur (MIHAN Multi-Modal SEZ)", "state": "Maharashtra", "lat": 21.1458, "lon": 79.0882},
    "nashik": {"name": "Nashik Pharma Cluster", "state": "Maharashtra", "lat": 19.9975, "lon": 73.7898},
    "aurangabad": {"name": "Aurangabad / Chhatrapati Sambhajinagar", "state": "Maharashtra", "lat": 19.8762, "lon": 75.3433},
    "kolhapur": {"name": "Kolhapur Agro-Industrial Hub", "state": "Maharashtra", "lat": 16.7050, "lon": 74.2433},
    
    # Delhi NCR, Haryana & UP
    "delhi": {"name": "New Delhi / NCR", "state": "Delhi", "lat": 28.6139, "lon": 77.2090},
    "new delhi": {"name": "New Delhi", "state": "Delhi", "lat": 28.6139, "lon": 77.2090},
    "gurugram": {"name": "Gurugram BioTech Corridor", "state": "Haryana", "lat": 28.4595, "lon": 77.0266},
    "gurgaon": {"name": "Gurugram BioTech Corridor", "state": "Haryana", "lat": 28.4595, "lon": 77.0266},
    "noida": {"name": "Noida / Greater Noida", "state": "Uttar Pradesh", "lat": 28.5355, "lon": 77.3910},
    "faridabad": {"name": "Faridabad Industrial Hub", "state": "Haryana", "lat": 28.4089, "lon": 77.3178},
    "lucknow": {"name": "Lucknow Regional Gateway", "state": "Uttar Pradesh", "lat": 26.8467, "lon": 80.9462},
    "kanpur": {"name": "Kanpur Logistics Hub", "state": "Uttar Pradesh", "lat": 26.4499, "lon": 80.3319},
    "varanasi": {"name": "Varanasi Eastern Hub", "state": "Uttar Pradesh", "lat": 25.3176, "lon": 82.9739},
    "agra": {"name": "Agra Logistics Hub", "state": "Uttar Pradesh", "lat": 27.1767, "lon": 78.0081},
    "meerut": {"name": "Meerut Western UP Corridor", "state": "Uttar Pradesh", "lat": 28.9845, "lon": 77.7064},
    
    # Gujarat
    "ahmedabad": {"name": "Ahmedabad Pharma Cluster", "state": "Gujarat", "lat": 23.0225, "lon": 72.5714},
    "changodar": {"name": "Ahmedabad (Changodar Hub)", "state": "Gujarat", "lat": 22.9200, "lon": 72.4400},
    "sanand": {"name": "Ahmedabad (Sanand GIDC)", "state": "Gujarat", "lat": 22.9926, "lon": 72.3804},
    "surat": {"name": "Surat Coastal Logistics Hub", "state": "Gujarat", "lat": 21.1702, "lon": 72.8311},
    "vadodara": {"name": "Vadodara Bio-Pharma Corridor", "state": "Gujarat", "lat": 22.3072, "lon": 73.1812},
    "baroda": {"name": "Vadodara Bio-Pharma Corridor", "state": "Gujarat", "lat": 22.3072, "lon": 73.1812},
    "rajkot": {"name": "Rajkot Industrial Hub", "state": "Gujarat", "lat": 22.3039, "lon": 70.8022},
    "vapi": {"name": "Vapi Chemical & Bulk Drugs Cluster", "state": "Gujarat", "lat": 20.3893, "lon": 72.9106},
    "ankleshwar": {"name": "Ankleshwar Bulk Drugs GIDC", "state": "Gujarat", "lat": 21.6264, "lon": 73.0152},
    
    # Tamil Nadu & Kerala
    "chennai": {"name": "Chennai Port & Bio-Nexus", "state": "Tamil Nadu", "lat": 13.0827, "lon": 80.2707},
    "sriperumbudur": {"name": "Chennai (Sriperumbudur SIPCOT)", "state": "Tamil Nadu", "lat": 12.9800, "lon": 79.9400},
    "coimbatore": {"name": "Coimbatore Healthcare Hub", "state": "Tamil Nadu", "lat": 11.0168, "lon": 76.9558},
    "madurai": {"name": "Madurai Southern Hub", "state": "Tamil Nadu", "lat": 9.9252, "lon": 78.1198},
    "kochi": {"name": "Kochi Port & Bio-Cold Hub", "state": "Kerala", "lat": 9.9312, "lon": 76.2673},
    "cochin": {"name": "Kochi Port & Bio-Cold Hub", "state": "Kerala", "lat": 9.9312, "lon": 76.2673},
    "thiruvananthapuram": {"name": "Thiruvananthapuram Bio360", "state": "Kerala", "lat": 8.5241, "lon": 76.9366},
    "trivandrum": {"name": "Thiruvananthapuram Bio360", "state": "Kerala", "lat": 8.5241, "lon": 76.9366},
    "kozhikode": {"name": "Kozhikode Malabar Hub", "state": "Kerala", "lat": 11.2588, "lon": 75.7804},
    
    # West Bengal & East
    "kolkata": {"name": "Kolkata Port & East Gateway", "state": "West Bengal", "lat": 22.5726, "lon": 88.3639},
    "howrah": {"name": "Howrah Logistics Junction", "state": "West Bengal", "lat": 22.5958, "lon": 88.2636},
    "siliguri": {"name": "Siliguri North-East Corridor Hub", "state": "West Bengal", "lat": 26.7271, "lon": 88.3953},
    "patna": {"name": "Patna Eastern Distribution Hub", "state": "Bihar", "lat": 25.5941, "lon": 85.1376},
    "ranchi": {"name": "Ranchi Bio-Hub", "state": "Jharkhand", "lat": 23.3441, "lon": 85.3096},
    "jamshedpur": {"name": "Jamshedpur Logistics Park", "state": "Jharkhand", "lat": 22.8046, "lon": 86.2029},
    "bhubaneswar": {"name": "Bhubaneswar Info-City Hub", "state": "Odisha", "lat": 20.2961, "lon": 85.8245},
    "cuttack": {"name": "Cuttack Logistics Hub", "state": "Odisha", "lat": 20.4625, "lon": 85.8828},
    "guwahati": {"name": "Guwahati North-East Gateway", "state": "Assam", "lat": 26.1445, "lon": 91.7362},
    
    # Rajasthan, Punjab, HP & MP
    "jaipur": {"name": "Jaipur Sitapura Pharma Corridor", "state": "Rajasthan", "lat": 26.9124, "lon": 75.7873},
    "jodhpur": {"name": "Jodhpur AIIMS Hub", "state": "Rajasthan", "lat": 26.2389, "lon": 73.0243},
    "udaipur": {"name": "Udaipur Industrial Hub", "state": "Rajasthan", "lat": 24.5854, "lon": 73.7125},
    "indore": {"name": "Indore Pithampur Pharma SEZ", "state": "Madhya Pradesh", "lat": 22.7196, "lon": 75.8577},
    "pithampur": {"name": "Indore (Pithampur Pharma SEZ)", "state": "Madhya Pradesh", "lat": 22.6130, "lon": 75.6830},
    "bhopal": {"name": "Bhopal Central Hub", "state": "Madhya Pradesh", "lat": 23.2599, "lon": 77.4126},
    "gwalior": {"name": "Gwalior Transit Hub", "state": "Madhya Pradesh", "lat": 26.2183, "lon": 78.1828},
    "chandigarh": {"name": "Chandigarh Tricity Capital Hub", "state": "Chandigarh", "lat": 30.7333, "lon": 76.7794},
    "mohali": {"name": "Mohali BioTech Park", "state": "Punjab", "lat": 30.7046, "lon": 76.7179},
    "baddi": {"name": "Baddi Pharma Corridor", "state": "Himachal Pradesh", "lat": 30.9578, "lon": 76.7914},
    "solan": {"name": "Solan Bio-Pharma Belt", "state": "Himachal Pradesh", "lat": 30.9045, "lon": 77.0967},
    "ludhiana": {"name": "Ludhiana Multi-Modal Terminal", "state": "Punjab", "lat": 30.9010, "lon": 75.8573},
    "amritsar": {"name": "Amritsar Border Express Logistics", "state": "Punjab", "lat": 31.6340, "lon": 74.8723},
    "dehradun": {"name": "Dehradun Selaqui Pharma Hub", "state": "Uttarakhand", "lat": 30.3165, "lon": 78.0322},
    "haridwar": {"name": "Haridwar SIDCUL Industrial Area", "state": "Uttarakhand", "lat": 29.9457, "lon": 78.1642},
    "goa": {"name": "Goa Verna Pharma Industrial Estate", "state": "Goa", "lat": 15.3563, "lon": 73.9450},
    "raipur": {"name": "Raipur Logistics Hub", "state": "Chhattisgarh", "lat": 21.2514, "lon": 81.6296}
}

def calculate_haversine_distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Computes great-circle distance between two coordinates in kilometers.
    """
    R = 6371.0  # Earth radius in kilometers
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = (math.sin(dlat / 2.0) ** 2 +
         math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) *
         math.sin(dlon / 2.0) ** 2)
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return round(R * c, 1)

def resolve_india_address_coordinates(address_text: str):
    """
    Resolves client address string to representative Indian geographic coordinates.
    Supports city names, landmarks, 6-digit Indian PIN codes, and direct (lat, lon) numbers.
    """
    if not address_text or not address_text.strip():
        return {"name": "New Delhi (AIIMS)", "lat": 28.5672, "lon": 77.2100}
    
    addr_clean = address_text.strip()
    addr_lower = addr_clean.lower()

    # 1. Check for direct numerical coordinates (e.g., "12.9716, 77.5946" or "22.57, 88.36")
    coord_match = re.search(r'([0-9]{1,2}\.[0-9]+)\s*,\s*([0-9]{2,3}\.[0-9]+)', addr_clean)
    if coord_match:
        try:
            c_lat = float(coord_match.group(1))
            c_lon = float(coord_match.group(2))
            if 6.0 <= c_lat <= 38.0 and 68.0 <= c_lon <= 98.0:
                return {"name": f"Custom Point ({c_lat:.4f}, {c_lon:.4f})", "lat": c_lat, "lon": c_lon}
        except Exception:
            pass

    # 2. Check known major cities / hubs dictionary
    for key, city_data in INDIA_MAJOR_CITIES.items():
        if key in addr_lower:
            return {"name": city_data["name"], "lat": city_data["lat"], "lon": city_data["lon"]}

    # 3. Check for 6-digit Indian PIN codes (Postal Index Numbers)
    pin_match = re.search(r'\b([1-9][0-9]{5})\b', addr_clean)
    if pin_match:
        p = pin_match.group(1)
        p2 = p[:2]
        if p2 == "11": return {"name": f"Delhi NCR (PIN {p})", "lat": 28.6139, "lon": 77.2090}
        elif p2 in ["12", "13"]: return {"name": f"Haryana (PIN {p})", "lat": 28.4595, "lon": 77.0266}
        elif p2 in ["14", "15"]: return {"name": f"Punjab (PIN {p})", "lat": 30.9010, "lon": 75.8573}
        elif p2 == "16": return {"name": f"Chandigarh / Mohali (PIN {p})", "lat": 30.7333, "lon": 76.7794}
        elif p2 == "17": return {"name": f"Himachal Pradesh / Baddi (PIN {p})", "lat": 30.9578, "lon": 76.7914}
        elif p2 in ["20", "21", "22", "23", "24", "25", "26", "27", "28"]: return {"name": f"Uttar Pradesh (PIN {p})", "lat": 26.8467, "lon": 80.9462}
        elif p2 in ["30", "31", "32", "33", "34"]: return {"name": f"Rajasthan / Jaipur (PIN {p})", "lat": 26.9124, "lon": 75.7873}
        elif p2 in ["36", "37", "38", "39"]: return {"name": f"Gujarat / Ahmedabad (PIN {p})", "lat": 23.0225, "lon": 72.5714}
        elif p2 == "40": return {"name": f"Mumbai Metro (PIN {p})", "lat": 19.0760, "lon": 72.8777}
        elif p2 == "41": return {"name": f"Pune / Western Maharashtra (PIN {p})", "lat": 18.5204, "lon": 73.8567}
        elif p2 == "42": return {"name": f"Nashik Region (PIN {p})", "lat": 19.9975, "lon": 73.7898}
        elif p2 == "44": return {"name": f"Nagpur / Vidarbha (PIN {p})", "lat": 21.1458, "lon": 79.0882}
        elif p2 in ["45", "46", "47", "48"]: return {"name": f"Madhya Pradesh / Indore (PIN {p})", "lat": 22.7196, "lon": 75.8577}
        elif p2 == "49": return {"name": f"Chhattisgarh / Raipur (PIN {p})", "lat": 21.2514, "lon": 81.6296}
        elif p2 == "50": return {"name": f"Hyderabad / Telangana (PIN {p})", "lat": 17.3850, "lon": 78.4867}
        elif p2 in ["51", "52", "53"]: return {"name": f"Andhra Pradesh (PIN {p})", "lat": 17.6868, "lon": 83.2185}
        elif p2 == "56": return {"name": f"Bengaluru Urban (PIN {p})", "lat": 12.9716, "lon": 77.5946}
        elif p2 in ["57", "58", "59"]: return {"name": f"Karnataka Region (PIN {p})", "lat": 12.2958, "lon": 76.6394}
        elif p2 == "60": return {"name": f"Chennai Metro (PIN {p})", "lat": 13.0827, "lon": 80.2707}
        elif p2 in ["61", "62", "63", "64"]: return {"name": f"Tamil Nadu Region (PIN {p})", "lat": 11.0168, "lon": 76.9558}
        elif p2 in ["67", "68", "69"]: return {"name": f"Kerala / Kochi (PIN {p})", "lat": 9.9312, "lon": 76.2673}
        elif p2 in ["70", "71", "72", "73", "74"]: return {"name": f"West Bengal / Kolkata (PIN {p})", "lat": 22.5726, "lon": 88.3639}
        elif p2 in ["75", "76"]: return {"name": f"Odisha / Bhubaneswar (PIN {p})", "lat": 20.2961, "lon": 85.8245}
        elif p2 in ["78", "79"]: return {"name": f"Assam / North East (PIN {p})", "lat": 26.1445, "lon": 91.7362}
        elif p2 in ["80", "81", "82", "83", "84", "85"]: return {"name": f"Bihar / Jharkhand (PIN {p})", "lat": 25.5941, "lon": 85.1376}

    # 4. Specific known hospital / institution keywords
    if "aiims" in addr_lower:
        return {"name": "AIIMS New Delhi", "lat": 28.5672, "lon": 77.2100}
    elif "tata memorial" in addr_lower:
        return {"name": "Tata Memorial Hospital, Mumbai", "lat": 19.0033, "lon": 72.8423}
    elif "apollo" in addr_lower:
        return {"name": "Apollo Hospitals, Chennai", "lat": 13.0604, "lon": 80.2505}
    elif "manipal" in addr_lower:
        return {"name": "Manipal Hospital, Bengaluru", "lat": 12.9592, "lon": 77.6499}
    elif "yashoda" in addr_lower:
        return {"name": "Yashoda Hospitals, Hyderabad", "lat": 17.4243, "lon": 78.4578}
    elif "medanta" in addr_lower:
        return {"name": "Medanta Hospital, Gurugram", "lat": 28.4398, "lon": 77.0426}
    elif "ruby hall" in addr_lower:
        return {"name": "Ruby Hall Clinic, Pune", "lat": 18.5320, "lon": 73.8770}
    elif "zydus" in addr_lower:
        return {"name": "Zydus Hospital, Ahmedabad", "lat": 23.0610, "lon": 72.5220}

    # Default fallback to Delhi central if unrecognized
    return {"name": f"Custom: {addr_clean[:25]}", "lat": 28.6139, "lon": 77.2090}

def estimate_india_transit_time(distance_km: float):
    """
    Estimates road transit duration across Indian highway corridors (NH-44, NH-48).
    Takes into account average freight speeds and handling stops.
    """
    if distance_km <= 35.0:
        mins = int(distance_km * 2.2) + 20
        return f"{mins} mins (Intra-City Express)"
    elif distance_km <= 150.0:
        hrs = round(distance_km / 45.0, 1)
        return f"{hrs} hrs (Regional Corridor)"
    elif distance_km <= 600.0:
        hrs = round(distance_km / 52.0, 1)
        return f"{hrs} hrs (National Highway Reefer)"
    else:
        days = round(distance_km / (55.0 * 18.0), 1)
        return f"{days} days (Long-Haul Inter-State or Air Express)"

def analyze_product_storage_requirements(product_name: str, category: str = "Pharma Biologic", notes: str = ""):
    """
    STEPS 1 TO 3: AI Storage Analysis
    Generates exact climate ranges, digital twin specifications, and automated regulatory standards lookup
    supporting CDSCO Good Distribution Practices, Schedule M, Indian Pharmacopoeia, and WHO GDP.
    """
    name_lower = product_name.lower()
    cat_lower = category.lower()

    if any(k in name_lower for k in ["mrna", "cryo", "deep freeze", "dna", "stem cell"]):
        spec = {
            "category": "Ultra-Cold Biologics & Vaccines",
            "temp_min": -80.0,
            "temp_max": -60.0,
            "temp_unit": "°C",
            "humidity_min": 0.0,
            "humidity_max": 30.0,
            "light_max_lux": 50,
            "pressure_min_kpa": 80.0,
            "pressure_max_kpa": 120.0,
            "mkt_threshold": -60.0,
            "activation_energy_kj": 100.0,
            "standards_ref": "CDSCO Deep Cold Guidelines, WHO PQS E003, FDA 21 CFR 211.142",
            "monitoring_frequency_sec": 30,
            "rationale": "Lipid nanoparticle encapsulation collapses if thermal threshold rises above -60°C. Total time and heat above limit is tracked strictly."
        }
    elif any(k in name_lower for k in ["vaccine", "covaxin", "covishield", "antibody", "mab", "insulin", "biologic", "serum", "plasma", "protein"]):
        spec = {
            "category": "Standard Cold Chain Biopharmaceuticals",
            "temp_min": 2.0,
            "temp_max": 8.0,
            "temp_unit": "°C",
            "humidity_min": 35.0,
            "humidity_max": 65.0,
            "light_max_lux": 80,
            "pressure_min_kpa": 85.0,
            "pressure_max_kpa": 115.0,
            "mkt_threshold": 8.0,
            "activation_energy_kj": 83.144,
            "standards_ref": "CDSCO Good Distribution Practices, Indian Pharmacopoeia (IP 2022), Schedule M, WHO GDP Annex 5",
            "monitoring_frequency_sec": 60,
            "rationale": "Protein denaturation occurs above 8.0°C; freeze-thaw precipitation occurs below 2.0°C. Exact cumulative heat exposure tracking required."
        }
    elif any(k in name_lower for k in ["berry", "berries", "strawberry", "blueberry", "fruit", "produce", "meat", "seafood", "dairy", "flower", "fresh", "herbal"]):
        spec = {
            "category": "Perishable Fresh Goods & Agri-Produce",
            "temp_min": 0.5,
            "temp_max": 3.5,
            "temp_unit": "°C",
            "humidity_min": 85.0,
            "humidity_max": 95.0,
            "light_max_lux": 150,
            "pressure_min_kpa": 90.0,
            "pressure_max_kpa": 110.0,
            "mkt_threshold": 4.0,
            "activation_energy_kj": 60.0,
            "standards_ref": "APEDA Cold Chain Standards, NCCD Operational Guidelines, UNECE Standard FFV-35",
            "monitoring_frequency_sec": 120,
            "rationale": "High relative humidity prevents cellular moisture loss while sub-4°C suppresses fungal sporulation and ethylene ripening."
        }
    elif any(k in name_lower for k in ["semiconductor", "wafer", "optical", "microchip", "silicon", "sensor"]):
        spec = {
            "category": "High-Precision Electronics & Optics",
            "temp_min": 18.0,
            "temp_max": 22.0,
            "temp_unit": "°C",
            "humidity_min": 30.0,
            "humidity_max": 40.0,
            "light_max_lux": 30,
            "pressure_min_kpa": 98.0,
            "pressure_max_kpa": 104.0,
            "mkt_threshold": 23.0,
            "activation_energy_kj": 70.0,
            "standards_ref": "SEMI E78 Cleanroom Standards, BIS Electronics Handling Norms, ISO 14644-1",
            "monitoring_frequency_sec": 60,
            "rationale": "Micro-condensation on sub-micron geometries causes irreversible galvanic corrosion. Strict RH bounding (30-40%) mandatory."
        }
    else:
        # Default Controlled Ambient
        spec = {
            "category": "Controlled Room Temperature (CRT) Goods",
            "temp_min": 15.0,
            "temp_max": 25.0,
            "temp_unit": "°C",
            "humidity_min": 30.0,
            "humidity_max": 60.0,
            "light_max_lux": 200,
            "pressure_min_kpa": 90.0,
            "pressure_max_kpa": 115.0,
            "mkt_threshold": 25.0,
            "activation_energy_kj": 83.144,
            "standards_ref": "IP 2022 Controlled Room Temperature, CDSCO Schedule M Guidelines",
            "monitoring_frequency_sec": 120,
            "rationale": "Standard stability profile maintaining chemical integrity without phase segregation."
        }

    spec["product_name"] = product_name
    spec["digital_twin_id"] = f"DT-{product_name[:3].upper()}-{abs(hash(product_name)) % 10000:04d}"
    spec["timestamp"] = datetime.now(timezone.utc).isoformat()
    return spec


def calculate_mkt(temp_list, delta_h=DEFAULT_ACTIVATION_ENERGY):
    """
    Calculates Mean Kinetic Temperature (MKT) via Arrhenius equation according to USP <1150>.
    temp_list: list of temperatures in Celsius.
    """
    if not temp_list:
        return 0.0
    
    n = len(temp_list)
    sum_exp = 0.0
    for t_c in temp_list:
        t_kelvin = t_c + 273.15
        if t_kelvin <= 0:
            t_kelvin = 0.1
        exponent = -delta_h / (R_GAS_CONST * t_kelvin)
        # guard against floating overflow
        exponent = max(-100.0, min(100.0, exponent))
        sum_exp += math.exp(exponent)
    
    mean_exp = sum_exp / n
    if mean_exp <= 0:
        return sum(temp_list) / n
    
    mkt_kelvin = (delta_h / R_GAS_CONST) / (-math.log(mean_exp))
    return round(mkt_kelvin - 273.15, 2)


def evaluate_sensor_telemetry(batch_data: dict, readings_list: list):
    """
    DIAGRAM 3 & PHASE 4 (STEPS 9 TO 11): AI Risk Analysis & Cumulative Exposure History.
    "Cumulative exposure history: Total time and heat above safe limits is remembered, not reset at each reading."
    """
    spec = json.loads(batch_data["storage_spec"]) if isinstance(batch_data.get("storage_spec"), str) else (batch_data.get("storage_spec") or {})
    temp_min = float(spec.get("temp_min", 2.0))
    temp_max = float(spec.get("temp_max", 8.0))
    hum_min = float(spec.get("humidity_min", 30.0))
    hum_max = float(spec.get("humidity_max", 65.0))
    light_max = float(spec.get("light_max_lux", 100))
    mkt_limit = float(spec.get("mkt_threshold", temp_max))
    delta_h = float(spec.get("activation_energy_kj", DEFAULT_ACTIVATION_ENERGY))

    if not readings_list:
        return {
            "current_temp": None,
            "current_humidity": None,
            "cumulative_heat_c_min": 0.0,
            "cumulative_minutes_above_limit": 0,
            "mkt": 0.0,
            "health_score": 100.0,
            "status_flag": "NORMAL",
            "breached": False,
            "excursion_active": False,
            "recommended_action": None
        }

    # Sort readings chronologically
    sorted_readings = sorted(readings_list, key=lambda r: r.get("timestamp", ""))
    temps = [r["temp_value"] for r in sorted_readings]
    humidities = [r["humidity_value"] for r in sorted_readings]
    lights = [r["light_value"] for r in sorted_readings]

    current = sorted_readings[-1]
    curr_t = current["temp_value"]
    curr_h = current["humidity_value"]
    curr_l = current["light_value"]

    # Calculate Cumulative Exposure (Memory of Every Mile)
    cumulative_heat_c_min = 0.0
    cumulative_freeze_c_min = 0.0
    minutes_above_limit = 0
    minutes_below_limit = 0
    humidity_excursions = 0
    light_excursions = 0

    # Assume standard delta between readings (default 15 minutes if not explicit)
    for i in range(len(sorted_readings)):
        t = sorted_readings[i]["temp_value"]
        h = sorted_readings[i]["humidity_value"]
        l = sorted_readings[i]["light_value"]

        # Delta time estimation
        dt_minutes = 15.0
        if i > 0:
            try:
                t1 = datetime.fromisoformat(sorted_readings[i-1]["timestamp"].replace("Z", "+00:00"))
                t2 = datetime.fromisoformat(sorted_readings[i]["timestamp"].replace("Z", "+00:00"))
                diff = (t2 - t1).total_seconds() / 60.0
                if 0 < diff < 120:
                    dt_minutes = diff
            except Exception:
                pass

        if t > temp_max:
            delta_heat = t - temp_max
            cumulative_heat_c_min += delta_heat * dt_minutes
            minutes_above_limit += int(dt_minutes)
        elif t < temp_min:
            delta_chill = temp_min - t
            cumulative_freeze_c_min += delta_chill * dt_minutes
            minutes_below_limit += int(dt_minutes)

        if h > hum_max or h < hum_min:
            humidity_excursions += 1
        if l > light_max:
            light_excursions += 1

    mkt = calculate_mkt(temps, delta_h)

    # Health Score computation (100 is pristine)
    # Penalties for heat exposure, freeze risk, humidity, and light
    penalty = 0.0
    penalty += (cumulative_heat_c_min * 0.8)
    penalty += (cumulative_freeze_c_min * 1.5)  # freezing is often more lethal for biologics
    penalty += (humidity_excursions * 2.0)
    penalty += (light_excursions * 1.5)

    health_score = max(5.0, round(100.0 - penalty, 1))

    # Evaluate current state and status transition
    is_currently_violating_temp = (curr_t > temp_max) or (curr_t < temp_min)
    is_critical_heat = is_currently_violating_temp and (curr_t > (temp_max + 2.0) or cumulative_heat_c_min > 50.0)
    is_critical_freeze = is_currently_violating_temp and (curr_t < (temp_min - 1.5) or cumulative_freeze_c_min > 20.0)

    if is_currently_violating_temp:
        if is_critical_heat or is_critical_freeze or health_score < 40.0:
            severity = "CRITICAL"
        else:
            severity = "WARNING"
        status_flag = "AT_RISK"
        excursion_active = True
    else:
        # Temperature is within safe bounds!
        severity = "INFO"
        status_flag = "NORMAL"
        excursion_active = False

    # Diagram 6: "The batch returns to its earlier status once conditions recover."
    can_recover = not is_currently_violating_temp

    # STEP 11: Corrective Actions Generator
    action_text = None
    reason_text = None

    if is_currently_violating_temp and curr_t > temp_max:
        reason_text = f"Instantaneous temperature {curr_t}°C exceeds ceiling ({temp_max}°C). Cumulative heat dose: {cumulative_heat_c_min:.1f} °C·min across {minutes_above_limit} mins."
        action_text = (
            f"DIAGNOSTIC RECOMMENDATION: 1) Increase reefer chill output by -2.5°C immediately. "
            f"2) Verify secondary thermal insulation barrier. 3) Inspect evaporator fan intake for icing/airflow obstruction. "
            f"4) If uncorrected within 20 mins, divert shipment to designated cold backup bay."
        )
    elif is_currently_violating_temp and curr_t < temp_min:
        reason_text = f"Sub-zero/low temperature {curr_t}°C breached minimum safe floor ({temp_min}°C). Risk of protein crystal precipitation."
        action_text = (
            f"CRYO-SAFETY ACTION: 1) Modulate ambient heater cycle to prevent freezing. "
            f"2) Move pallet from direct cold airflow path. 3) Inspect temperature sensor calibration."
        )
    elif cumulative_heat_c_min > 25.0:
        reason_text = f"Current reading {curr_t}°C is now within range, but cumulative heat exposure ({cumulative_heat_c_min:.1f} °C·min) has reduced shelf life by ~{min(20, round(cumulative_heat_c_min * 0.35))} days."
        action_text = (
            f"STABILITY ADVISORY: Prioritize this batch for first-expiry-first-out (FEFO) dispensing upon receipt. Log incident into SAP Quality Notification."
        )
    elif curr_h > hum_max:
        reason_text = f"Relative humidity {curr_h}% exceeds safe ceiling ({hum_max}%)."
        action_text = "Activate desiccant circulation fan; inspect moisture barrier wrap on pallet base."

    # Can batch recover from At Risk to earlier status?
    # Diagram 6: "The batch returns to its earlier status once conditions recover."
    can_recover = (not is_currently_violating_temp) and (severity != "CRITICAL") and (health_score >= 60.0)

    return {
        "current_temp": curr_t,
        "current_humidity": curr_h,
        "current_light": curr_l,
        "temp_min": temp_min,
        "temp_max": temp_max,
        "humidity_min": hum_min,
        "humidity_max": hum_max,
        "light_max": light_max,
        "cumulative_heat_c_min": round(cumulative_heat_c_min, 2),
        "cumulative_freeze_c_min": round(cumulative_freeze_c_min, 2),
        "minutes_above_limit": minutes_above_limit,
        "minutes_below_limit": minutes_below_limit,
        "mkt": mkt,
        "mkt_threshold": mkt_limit,
        "health_score": health_score,
        "severity": severity,
        "status_flag": status_flag,
        "excursion_active": excursion_active,
        "can_recover": can_recover,
        "reason": reason_text,
        "recommended_action": action_text,
        "readings_count": len(sorted_readings)
    }
