"""Acceptance tests for the sandbox demo (hidden from the LLM with --hide-tests)."""
import pytest
from sensors import parse_payload, sensor_name


def test_json_object():
    assert parse_payload(b'{"temperature": 23.5, "humidity": 41}') == {"temperature": 23.5, "humidity": 41}


def test_bare_number_is_wrapped():
    assert parse_payload(b"512") == {"value": 512}


def test_garbage_is_kept_raw():
    assert parse_payload(b"hello") == {"raw": "hello"}


def test_empty_payload_rejected():
    with pytest.raises(ValueError):
        parse_payload(b"   ")


def test_sensor_name():
    assert sensor_name("arduino/thermo") == "thermo"
    assert sensor_name("arduino/buttons") == "buttons"
