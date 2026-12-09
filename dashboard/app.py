"""Flask web dashboard: JSON API + a page that polls it every second."""
import os
import time

from flask import Flask, jsonify, render_template

from .store import SensorStore


def create_app(store=None, start_mqtt=None, listener=None):
    """Build the Flask app.

    start_mqtt defaults to True unless DASHBOARD_NO_MQTT=1. Tests pass a store
    and start_mqtt=False so no broker is ever needed.
    """
    app = Flask(__name__)
    store = store or SensorStore()
    if start_mqtt is None:
        start_mqtt = os.environ.get("DASHBOARD_NO_MQTT") != "1"
    host = os.environ.get("MQTT_HOST", "192.168.232.253")
    port = int(os.environ.get("MQTT_PORT", "1883"))

    if listener is None and start_mqtt:
        from .mqtt_client import MqttListener

        listener = MqttListener(store, host=host, port=port)
        listener.start()

    app.config["STORE"] = store
    app.config["LISTENER"] = listener
    started = time.time()

    def mqtt_status():
        if listener is None:
            return {"connected": False, "broker": "%s:%s" % (host, port),
                    "last_error": "MQTT disabled", "last_connected": None,
                    "last_disconnected": None}
        return listener.status()

    @app.route("/")
    def index():
        return render_template("index.html")

    @app.route("/health")
    def health():
        return jsonify({"status": "ok", "uptime_s": round(time.time() - started, 1)})

    @app.route("/api/status")
    def api_status():
        return jsonify({"mqtt": mqtt_status(), "stats": store.stats(),
                        "topics": list(store.topics), "server_time": time.time()})

    @app.route("/api/sensors")
    def api_sensors():
        return jsonify({"sensors": store.snapshot(), "server_time": time.time()})

    @app.route("/api/sensors/<path:name>")
    def api_sensor(name):
        topic = name if name.startswith("arduino/") else "arduino/" + name
        if topic not in store.topics:
            return jsonify({"error": "unknown sensor", "topic": topic}), 404
        return jsonify({"topic": topic, "latest": store.latest(topic),
                        "history": store.history(topic)})

    return app


def main():
    app = create_app()
    port = int(os.environ.get("PORT", "5000"))
    try:
        from waitress import serve

        serve(app, host="0.0.0.0", port=port, threads=8)
    except ImportError:
        app.run(host="0.0.0.0", port=port, threaded=True)


if __name__ == "__main__":
    main()
