# Real-Time IoT Monitoring Dashboard

Flask dashboard for an Arduino UNO R4 WiFi publishing JSON over MQTT
(`arduino/thermo`, `arduino/distance`, `arduino/knob`, `arduino/movement`, `arduino/buttons`).

- Live values update every second (page polls the JSON API), MQTT connection status shown.
- Malformed JSON and unknown topics are ignored and counted; the app never crashes on bad input.
- Auto-reconnects when the broker drops; shows "No data yet" / "disconnected" without a broker.

API: `GET /health`, `GET /api/status`, `GET /api/sensors`, `GET /api/sensors/<name>` (e.g. `thermo`).

## Run locally (Windows PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
$env:MQTT_HOST="192.168.232.253"; $env:MQTT_PORT="1883"   # defaults
.venv\Scripts\python -m dashboard          # http://localhost:5000
```

Fake data away from class (needs any local broker, e.g. Mosquitto):

```powershell
.venv\Scripts\python tools\fake_publisher.py --host localhost
$env:MQTT_HOST="localhost"; .venv\Scripts\python -m dashboard
```

## Tests (no Arduino or broker needed)

```powershell
.venv\Scripts\python -m pytest -v
```

## Docker

```powershell
docker build -t iot-dashboard .
docker run -d --name iot-dashboard -p 5000:5000 -e MQTT_HOST=192.168.232.253 iot-dashboard
# or
docker compose up -d --build
```

## CI/CD

`Jenkinsfile` (Windows agent, `bat` steps): checkout -> venv -> compileall -> pytest ->
docker build -> redeploy container -> verify `/health` with retries. Polls SCM every 2 minutes.
