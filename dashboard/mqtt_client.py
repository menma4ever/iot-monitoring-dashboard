"""MQTT listener: subscribes to the sensor topics and feeds the store.

Uses paho-mqtt's background loop with connect_async, so the app starts even
when the broker is unreachable and keeps retrying / reconnecting on its own.
"""
import logging
import threading
import time

import paho.mqtt.client as mqtt

log = logging.getLogger(__name__)


class MqttListener:
    def __init__(self, store, host="192.168.232.253", port=1883, client_id=None):
        self.store = store
        self.host = host
        self.port = int(port)
        self._lock = threading.Lock()
        self.connected = False
        self.last_connected = None
        self.last_disconnected = None
        self.connect_attempts = 0
        self.last_error = None
        self.client = mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2,
            client_id=client_id or "iot-dashboard-%d" % int(time.time()),
        )
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.on_message = self._on_message
        self.client.reconnect_delay_set(min_delay=1, max_delay=10)

    # paho callbacks -------------------------------------------------------
    def _on_connect(self, client, userdata, flags, reason_code, properties=None):
        if reason_code.is_failure:
            with self._lock:
                self.connected = False
                self.last_error = "connect refused: %s" % reason_code
            return
        with self._lock:
            self.connected = True
            self.last_connected = time.time()
            self.last_error = None
        for topic in self.store.topics:
            client.subscribe(topic)
        log.info("Connected to %s:%s", self.host, self.port)

    def _on_disconnect(self, client, userdata, flags, reason_code, properties=None):
        with self._lock:
            self.connected = False
            self.last_disconnected = time.time()
            self.last_error = "disconnected: %s" % reason_code
        log.warning("Disconnected from broker (%s); paho will reconnect", reason_code)

    def _on_message(self, client, userdata, msg):
        try:
            self.store.process_message(msg.topic, msg.payload)
        except Exception:  # never let a bad message kill the network thread
            log.exception("error processing message on %s", msg.topic)

    # public ---------------------------------------------------------------
    def start(self):
        """Start connecting in the background (non-blocking, retries forever)."""
        self.connect_attempts += 1
        try:
            self.client.connect_async(self.host, self.port, keepalive=30)
        except Exception as exc:  # e.g. bad hostname
            self.last_error = str(exc)
        self.client.loop_start()

    def stop(self):
        self.client.loop_stop()
        try:
            self.client.disconnect()
        except Exception:
            pass

    def status(self):
        with self._lock:
            return {
                "connected": self.connected,
                "broker": "%s:%s" % (self.host, self.port),
                "last_connected": self.last_connected,
                "last_disconnected": self.last_disconnected,
                "last_error": self.last_error,
            }
