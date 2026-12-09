import pytest

from dashboard.app import create_app
from dashboard.store import SensorStore, TOPICS


class FakeMsg:
    def __init__(self, topic, payload):
        self.topic, self.payload = topic, payload


@pytest.fixture
def store():
    return SensorStore()


@pytest.fixture
def client(store):
    app = create_app(store=store, start_mqtt=False)
    app.testing = True
    return app.test_client()


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.get_json()["status"] == "ok"


def test_index_page(client):
    r = client.get("/")
    assert r.status_code == 200 and b"Real-Time IoT Monitoring Dashboard" in r.data


def test_status_without_broker(client):
    j = client.get("/api/status").get_json()
    assert j["mqtt"]["connected"] is False
    assert j["stats"]["has_data"] is False
    assert j["topics"] == list(TOPICS)


def test_sensors_no_data(client):
    j = client.get("/api/sensors").get_json()
    assert all(v["latest"] is None for v in j["sensors"].values())


def test_sensors_after_messages(client, store):
    store.process_message("arduino/thermo", b'{"temperature": 23.42, "humidity": 38.5}')
    store.process_message("arduino/buttons", b'{"A": true, "B": false, "C": false}')
    store.process_message("arduino/thermo", b"bad")
    store.process_message("nope/topic", b"{}")
    j = client.get("/api/sensors").get_json()["sensors"]
    assert j["arduino/thermo"]["latest"]["data"] == {"temperature": 23.42, "humidity": 38.5}
    assert j["arduino/buttons"]["latest"]["data"] == {"A": True, "B": False, "C": False}
    st = client.get("/api/status").get_json()["stats"]
    assert st["invalid_messages"] == 1 and st["unsupported_messages"] == 1
    assert st["total_messages"] == 2


def test_single_sensor_endpoint(client, store):
    store.process_message("arduino/knob", b'{"value": 6, "pressed": false}')
    j = client.get("/api/sensors/knob").get_json()
    assert j["topic"] == "arduino/knob" and j["latest"]["data"]["value"] == 6
    assert client.get("/api/sensors/bogus").status_code == 404


def test_mqtt_on_message_never_raises(store):
    """Feed messages through the real paho callback without any broker."""
    from dashboard.mqtt_client import MqttListener

    listener = MqttListener(store, host="127.0.0.1", port=1)
    listener._on_message(None, None, FakeMsg("arduino/distance", b'{"distance_mm": 429}'))
    listener._on_message(None, None, FakeMsg("arduino/distance", b"\x00\x01"))
    listener._on_message(None, None, FakeMsg("x/y", b"{}"))
    assert store.latest("arduino/distance")["data"] == {"distance_mm": 429}
    assert listener.status()["connected"] is False


def test_listener_status_tracks_disconnect(store):
    from dashboard.mqtt_client import MqttListener
    from paho.mqtt.reasoncodes import ReasonCode
    from paho.mqtt.packettypes import PacketTypes

    listener = MqttListener(store, host="127.0.0.1", port=1)

    class FakeClient:
        subs = []

        def subscribe(self, t):
            self.subs.append(t)

    fc = FakeClient()
    listener._on_connect(fc, None, None, ReasonCode(PacketTypes.CONNACK, identifier=0))
    assert listener.status()["connected"] is True
    assert sorted(fc.subs) == sorted(TOPICS)
    listener._on_disconnect(fc, None, None, ReasonCode(PacketTypes.DISCONNECT, identifier=0))
    assert listener.status()["connected"] is False
