# Flask web application development

## Application factory pattern
```python
from flask import Flask, jsonify, render_template

def create_app(config=None):
    app = Flask(__name__)
    app.config.update(config or {})

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/api/latest")
    def latest():
        return jsonify(app.config["STORE"].snapshot())

    return app
```
A factory makes testing easy: each test builds a fresh app with its own config (e.g. a fake data store, MQTT disabled).

## Routes, JSON responses and status codes
`@app.get` / `@app.post` are shortcuts for `@app.route(..., methods=[...])`. `jsonify(dict)` returns `application/json`.
Return a tuple for status codes: `return jsonify(error="unknown sensor"), 404`. Read request JSON with `request.get_json(silent=True)`.
A health endpoint `GET /health -> {"status": "ok"}` is useful for Docker and Jenkins smoke tests.

## Templates and static files
Templates live in `templates/` (Jinja2), static assets in `static/`. Link assets with `{{ url_for('static', filename='app.js') }}`.
Load Chart.js from a CDN `<script src="https://cdn.jsdelivr.net/npm/chart.js"></script>` or vendor it into `static/` for offline use.

## Running the server
Development: `flask --app dashboard.app run --host 0.0.0.0 --port 5000` or `app.run(host="0.0.0.0", port=5000, threaded=True)`.
Bind to `0.0.0.0` inside Docker so the port is reachable from outside the container.
Use `threaded=True` (default in recent Flask) so a long-lived SSE stream does not block other requests.
Do NOT use `debug=True` with a background MQTT thread: the reloader starts the app twice, creating two MQTT clients. Use `use_reloader=False`.
Production: `waitress-serve --port=5000 dashboard.app:app` (works on Windows) or gunicorn on Linux with `--worker-class gthread`.

## Starting background work with the app
Start the MQTT client once, in the factory or in a `main()` function, not at import time, and allow disabling it via config
(`app.config["MQTT_ENABLED"] = False`) so tests do not try to reach the broker.

## Configuration from environment
`BROKER = os.environ.get("MQTT_BROKER", "192.168.232.253")`, `PORT = int(os.environ.get("MQTT_PORT", "1883"))`.
Environment variables let the same image run in Docker, Jenkins and on a laptop.
