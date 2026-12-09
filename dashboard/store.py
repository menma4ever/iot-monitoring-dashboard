"""Thread-safe storage for the latest sensor readings and a short history."""
import json
import threading
import time
from collections import deque

TOPICS = (
    "arduino/thermo",
    "arduino/distance",
    "arduino/knob",
    "arduino/movement",
    "arduino/buttons",
)


def parse_payload(payload):
    """Decode an MQTT payload into a dict. Raises ValueError if malformed.

    Accepts a JSON object, or a bare JSON number/bool (wrapped as {"value": x}).
    """
    if isinstance(payload, (bytes, bytearray)):
        try:
            payload = payload.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError("payload is not UTF-8") from exc
    try:
        data = json.loads(payload)
    except (TypeError, json.JSONDecodeError) as exc:
        raise ValueError("payload is not valid JSON") from exc
    if isinstance(data, dict):
        if not data:
            raise ValueError("empty JSON object")
        return data
    if isinstance(data, (int, float, bool)):
        return {"value": data}
    raise ValueError("unsupported JSON type: %s" % type(data).__name__)


class SensorStore:
    def __init__(self, topics=TOPICS, history_size=50):
        self.topics = tuple(topics)
        self.history_size = history_size
        self._lock = threading.Lock()
        self._latest = {}
        self._history = {t: deque(maxlen=history_size) for t in self.topics}
        self._counts = {t: 0 for t in self.topics}
        self.invalid_count = 0
        self.unsupported_count = 0
        self.last_error = None

    def process_message(self, topic, payload, timestamp=None):
        """Store a message. Returns True if accepted, False if rejected (never raises)."""
        ts = time.time() if timestamp is None else timestamp
        if topic not in self.topics:
            with self._lock:
                self.unsupported_count += 1
            return False
        try:
            data = parse_payload(payload)
        except ValueError as exc:
            with self._lock:
                self.invalid_count += 1
                self.last_error = "%s: %s" % (topic, exc)
            return False
        entry = {"data": data, "timestamp": ts}
        with self._lock:
            self._latest[topic] = entry
            self._history[topic].append(entry)
            self._counts[topic] += 1
        return True

    def latest(self, topic):
        with self._lock:
            entry = self._latest.get(topic)
            return dict(entry) if entry else None

    def history(self, topic):
        with self._lock:
            return list(self._history.get(topic, ()))

    def snapshot(self):
        """All topics: latest value, history and count. None latest = no data yet."""
        with self._lock:
            return {
                t: {
                    "latest": self._latest.get(t),
                    "history": list(self._history[t]),
                    "count": self._counts[t],
                }
                for t in self.topics
            }

    def stats(self):
        with self._lock:
            return {
                "messages": dict(self._counts),
                "total_messages": sum(self._counts.values()),
                "invalid_messages": self.invalid_count,
                "unsupported_messages": self.unsupported_count,
                "last_error": self.last_error,
                "has_data": bool(self._latest),
            }
