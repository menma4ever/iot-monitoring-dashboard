import pytest
from app import app
import sensors
import json
from http import HTTPStatus

@pytest.fixture(autouse=True)
def clear_store():
    sensors.clear()

@pytest.mark.parametrize("topic, payload", [
    ("arduino/thermo", '{"temperature": 25, "humidity": 60}'),
    ("arduino/distance", '{"distance_mm":150}'),
    ("arduino/knob", '{"value": 10, "pressed": false}'),
    ("arduino/movement", '{"x": 0, "y": 0, "z": 0, "roll": 0, "pitch": 0, "yaw": 0}'),
    ("arduino/buttons", '{"A": true, "B": false, "C": true}')
])
def test_valid_payloads(topic, payload):
    assert sensors.update(topic, payload)
    latest = sensors.get_latest()
    assert topic in latest
    assert latest[topic] == json.loads(payload)

def test_integer_values():
    payload = '{"x": 0.008, "y": 0.009, "z": 1, "roll": 0, "pitch": 0, "yaw": 0}'
    assert sensors.update("arduino/movement", payload)
    latest = sensors.get_latest()
    assert latest["arduino/movement"] == json.loads(payload)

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
    assert sensors.get_latest() == {}

def test_index_route():
    with app.test_client() as client:
        response = client.get('/')
        assert response.status_code == HTTPStatus.OK
        assert response.data == b'IoT Monitoring Dashboard'

def test_api_sensors_route():
    sensors.update("arduino/thermo", '{"temperature": 25, "humidity": 60}')
    with app.test_client() as client:
        response = client.get('/api/sensors')
        assert response.status_code == HTTPStatus.OK
        assert response.get_json()["arduino/thermo"]["temperature"] == 25
        assert response.get_json()["arduino/thermo"]["humidity"] == 60
