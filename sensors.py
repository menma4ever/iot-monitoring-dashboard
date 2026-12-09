import json
import threading
from datetime import datetime

TOPICS = [
    "arduino/thermo",
    "arduino/distance",
    "arduino/knob",
    "arduino/movement",
    "arduino/buttons"
]

EXPECTED_PAYLOADS = {
    "arduino/thermo": {"temperature": (int, float), "humidity": (int, float)},
    "arduino/distance": {"distance_mm": (int, float)},
    "arduino/knob": {"value": (int, float), "pressed": bool},
    "arduino/movement": {"x": (int, float), "y": (int, float), "z": (int, float), "roll": (int, float), "pitch": (int, float), "yaw": (int, float)},
    "arduino/buttons": {"A": bool, "B": bool, "C": bool}
}

latest_values = {}
lock = threading.Lock()

def parse_payload(topic, payload):
    if topic not in TOPICS:
        return None
    
    try:
        if isinstance(payload, bytes):
            payload = payload.decode('utf-8')
        data = json.loads(payload)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None
    
    expected_keys = EXPECTED_PAYLOADS.get(topic, {})
    if not isinstance(data, dict) or set(data.keys()) != set(expected_keys.keys()):
        return None
    
    for key, expected_types in expected_keys.items():
        if not isinstance(data[key], expected_types):
            return None
        if isinstance(data[key], bool) and expected_types in [(int, float), int, float]:
            return None
    
    return data

def update(topic, payload):
    parsed_data = parse_payload(topic, payload)
    if parsed_data is None:
        return False
    
    with lock:
        latest_values[topic] = {
            "data": parsed_data,
            "timestamp": datetime.now().isoformat()
        }
    
    return True

def get_latest():
    with lock:
        return {topic: value['data'] for topic, value in latest_values.items()}

def clear():
    with lock:
        latest_values.clear()
