import pytest
from app import app
import sensors
import json

@pytest.fixture(autouse=True)
def clear_store():
    sensors.clear()

def test_valid_payloads():
    valid_payloads = {
        "arduino/thermo": '{"temperature": 25, "humidity": 60}',
        "arduino/distance": '{"distance_mm": 150}',
        "arduino/knob": '{"value": 10, "pressed": false}',
        "arduino/movement": '{"x": 0, "y": 0, "z": 0, "roll": 0, "pitch": 0, "yaw": 0}',
        "arduino/buttons": '{"A": true, "B": false, C: true}'
    }
    
    for topic, payload in valid_payloads.items():
        assert sensors.update(topic, payload)
        latest = sensors.get_latest()
        assert topic in latest
        assert latest[topic]['data'] == json.loads(payload)

def test_integer_values():
    payload = '{"yaw": 0}'
    assert sensors.update("arduino/movement", payload)
    latest = sensors.get_latest()
    assert latest["arduino/movement"]['data'] == json.loads(payload)

def test_invalid_json():
    assert not sensors.update("arduino/thermo", b"not json")

def test_unsupported_topic():
    assert not sensors.update("arduino/unknown", '{"temperature": 25, "humidity": 60}')

def test_missing_key():
    assert not sensors.update("arduino/thermo", '{"temperature": 25}')

def test_wrong_type():
    assert not sensors.update("arduino/thermo", '{"temperature": "25", "humidity": 60}')
    assert not sensors.update("arduino/distance", '{"distance_mm": true}')

def test_clear():
    sensors.update("arduino/thermo", '{"temperature": 25, "humidity": 60}')
    sensors.clear()
    assert sensors.get_latest() ==