import json
import threading

import pytest

from dashboard.store import SensorStore, parse_payload, TOPICS


def test_parse_json_object():
    assert parse_payload(b'{"temperature": 23.5}') == {"temperature": 23.5}


def test_parse_bare_number_is_wrapped():
    assert parse_payload("42") == {"value": 42}


@pytest.mark.parametrize("bad", [b"not json", b'{"a": ', b"[]", b'"text"', b"{}", b"\xff\xfe", b""])
def test_parse_rejects_malformed(bad):
    with pytest.raises(ValueError):
        parse_payload(bad)


def test_store_and_retrieve_latest():
    s = SensorStore()
    assert s.process_message("arduino/thermo", b'{"temperature": 21.0}', timestamp=1)
    assert s.process_message("arduino/thermo", b'{"temperature": 22.0}', timestamp=2)
    assert s.latest("arduino/thermo") == {"data": {"temperature": 22.0}, "timestamp": 2}
    assert [e["data"]["temperature"] for e in s.history("arduino/thermo")] == [21.0, 22.0]


def test_history_is_bounded():
    s = SensorStore(history_size=3)
    for i in range(10):
        s.process_message("arduino/knob", json.dumps({"value": i}))
    assert [e["data"]["value"] for e in s.history("arduino/knob")] == [7, 8, 9]


def test_no_data_state():
    s = SensorStore()
    assert s.latest("arduino/distance") is None
    snap = s.snapshot()
    assert set(snap) == set(TOPICS)
    assert all(v["latest"] is None and v["count"] == 0 for v in snap.values())
    assert s.stats()["has_data"] is False


def test_invalid_message_counted_and_ignored():
    s = SensorStore()
    s.process_message("arduino/thermo", b'{"temperature": 20}')
    assert s.process_message("arduino/thermo", b"garbage") is False
    assert s.latest("arduino/thermo")["data"] == {"temperature": 20}
    st = s.stats()
    assert st["invalid_messages"] == 1 and st["total_messages"] == 1
    assert "arduino/thermo" in st["last_error"]


def test_unsupported_topic_counted_and_ignored():
    s = SensorStore()
    assert s.process_message("arduino/unknown", b'{"x": 1}') is False
    assert s.process_message("other/topic", b"whatever") is False
    st = s.stats()
    assert st["unsupported_messages"] == 2 and st["total_messages"] == 0
    assert "arduino/unknown" not in s.snapshot()


def test_all_five_topics_accepted():
    s = SensorStore()
    for t in TOPICS:
        assert s.process_message(t, b'{"value": 1}')
    assert s.stats()["messages"] == {t: 1 for t in TOPICS}


def test_thread_safety():
    s = SensorStore(history_size=1000)

    def worker():
        for i in range(200):
            s.process_message("arduino/distance", json.dumps({"distance_mm": i}))

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert s.stats()["messages"]["arduino/distance"] == 1600


REAL_PAYLOADS = {
    "arduino/thermo": {"temperature": 23.42, "humidity": 38.5},
    "arduino/distance": {"distance_mm": 429},
    "arduino/knob": {"value": 6, "pressed": False},
    "arduino/movement": {"x": 0.008, "y": 0.007, "z": 1.009, "pitch": 0.43, "roll": 0.37, "yaw": 0},
    "arduino/buttons": {"A": False, "B": False, "C": False},
}


@pytest.mark.parametrize("topic,payload", list(REAL_PAYLOADS.items()))
def test_real_arduino_payloads(topic, payload):
    s = SensorStore()
    assert s.process_message(topic, json.dumps(payload).encode())
    assert s.latest(topic)["data"] == payload


def test_fake_publisher_matches_real_shapes():
    from tools.fake_publisher import fake_messages

    msgs = fake_messages(3)
    assert set(msgs) == set(REAL_PAYLOADS)
    for topic, payload in msgs.items():
        assert set(payload) == set(REAL_PAYLOADS[topic]), topic
