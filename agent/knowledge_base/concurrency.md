# Concurrency and thread safety

## Why it matters for an MQTT + Flask app
The paho network thread (from `loop_start()`) writes sensor data while Flask request threads read it. Shared mutable state
(dicts, lists, deques) must be protected or races produce inconsistent snapshots ("dictionary changed size during iteration").

## A thread-safe sensor store
```python
import threading, time
from collections import deque

class SensorStore:
    def __init__(self, history=100):
        self._lock = threading.Lock()
        self._latest = {}
        self._history = {}
        self._maxlen = history

    def update(self, topic, value):
        with self._lock:
            entry = {"value": value, "ts": time.time()}
            self._latest[topic] = entry
            self._history.setdefault(topic, deque(maxlen=self._maxlen)).append(entry)

    def snapshot(self):
        with self._lock:                      # copy under the lock, serialize outside it
            return {t: dict(e) for t, e in self._latest.items()}

    def history(self, topic):
        with self._lock:
            return list(self._history.get(topic, ()))
```
`deque(maxlen=N)` keeps a bounded rolling window: old points drop off automatically, so memory stays constant.

## Rules of thumb
- Hold a lock only for the copy, never during I/O or JSON encoding.
- Return copies from getters so callers cannot mutate internal state.
- `threading.Lock` is not re-entrant; use `RLock` if a locked method calls another locked method.
- `queue.Queue` is already thread safe: good for handing events from the MQTT thread to SSE clients (one queue per client).
- `threading.Event` signals shutdown: `stop = threading.Event(); while not stop.is_set(): ...`.
- Daemon threads (`daemon=True`) do not block interpreter exit.

## Fan-out to many SSE clients
Keep a set of per-client `queue.Queue(maxsize=100)` objects guarded by a lock. On each MQTT message, `put_nowait` into each
queue and drop the client (or the message) on `queue.Full` so a slow browser cannot block the MQTT thread.

## Testing concurrency
Start several threads that call `update()` while another calls `snapshot()` in a loop; assert no exception and final counts are right.
Use `threading.Barrier` to start them at once. Keep such tests short (< 1 s).
