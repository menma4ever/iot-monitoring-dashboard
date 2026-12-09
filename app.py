from flask import Flask, jsonify, render_template_string
import sensors
import paho.mqtt.client as mqtt
from paho.mqtt.client import CallbackAPIVersion

app = Flask(__name__)

mqtt_client = mqtt.Client(client_id="", clean_session=True, userdata=None, protocol=mqtt.MQTTv311, transport="tcp", reconnect_on_failure=True, callback_api_version=CallbackAPIVersion.VERSION2)

def on_connect(client, userdata, flags, reason_code, properties):
    global connected
    if reason_code == 0:
        connected = True
        for topic in sensors.TOPICS:
            client.subscribe(topic)

def on_message(client, userdata, msg):
    sensors.update(msg.topic, msg.payload)

def on_disconnect(client, userdata, disconnect_flags, reason_code, properties):
    global connected
    connected = False

mqtt_client.on_connect = on_connect
mqtt_client.on_message = on_message
mqtt_client.on_disconnect = on_disconnect

mqtt_client.connect_async(host="192.168.232.253", port=1883, keepalive=60)
mqtt_client.loop_start()

@app.route("/")
def index():
    return render_template_string('''
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Real-Time IoT Monitoring Dashboard</title>
    <style>
        body { font-family: Arial, sans-serif; background-color: #121212; color: #ffffff; margin: 0; padding: 20px; }
        .header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }
        .header h1 { margin: 0; }
        .status-badge { padding: 5px 10px; border-radius: 5px; font-weight: bold; }
        .status-badge.connected { background-color: #4caf50; }
        .status-badge.disconnected { background-color: #f44336; }
        .card { background-color: #212121; border: 1px solid #444; padding: 10px; margin-bottom: 10px; border-radius: 5px; }
        .card-title { font-weight: bold; margin-bottom: 5px; }
        .card-label { font-size: 0.9em; color: #aaa; }
        .card-content { margin-top: 5px; }
        .grid-container { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 10px; }
        @media (max-width: 600px) {
            .grid-container { grid-template-columns: 1fr; }
        }
    </style>
</head>
<body>
    <div class="header">
        <h1>Real-Time IoT Monitoring Dashboard</h1>
        <div>
            <span id="status" class="status-badge disconnected">Disconnected</span>
            <span id="last-refresh" style="margin-left: 10px;">Last Refresh: Never</span>
        </div>
    </div>
    <div class="grid-container" id="dashboard">
        <div class="card" id="arduino-thermo">
            <div class="card-title">Thermometer</div>
            <div class="card-label">arduino/thermo</div>
            <div class="card-content">No data yet</div>
        </div>
        <div class="card" id="arduino-distance">
            <div class="card-title">Distance Sensor</div>
            <div class="card-label">arduino/distance</div>
            <div class="card-content">No data yet</div>
        </div>
        <div class="card" id="arduino-knob">
            <div class="card-title">Knob</div>
            <div class="card-label">arduino/knob</div>
            <div class="card-content">No data yet</div>
        </div>
        <div class="card" id="arduino-movement">
            <div class="card-title">Movement Sensor</div>
            <div class="card-label">arduino/movement</div>
            <div class="card-content">No data yet</div>
        </div>
        <div class="card" id="arduino-buttons">
            <div class="card-title">Buttons</div>
            <div class="card-label">arduino/buttons</div>
            <div class="card-content">No data yet</div>
        </div>
    </div>

    <script>
        const topics = {
            "arduino/thermo": "arduino-thermo",
            "arduino/distance": "arduino-distance",
            "arduino/knob": "arduino-knob",
            "arduino/movement": "arduino-movement",
            "arduino/buttons": "arduino-buttons"
        };
        const dashboard = document.getElementById('dashboard');
        const statusElement = document.getElementById('status');
        const lastRefreshElement = document.getElementById('last-refresh');

        function updateDashboard(data) {
            Object.keys(topics).forEach(topic => {
                const card = document.getElementById(topics[topic]);
                const content = card.querySelector('.card-content');
                if (data[topic]) {
                    const entries = Object.entries(data[topic]);
                    content.innerHTML = entries.map(([key, value]) => {
                        if (key === 'temperature') return `${key}: ${value} &deg;C`;
                        if (key === 'humidity') return `${key}: ${value} %`;
                        if (key === 'distance_mm') return `${key}: ${value} mm`;
                        if (key === 'pressed') return `${key}: ${value ? 'Pressed' : 'Released'}`;
                        return `${key}: ${value}`;
                    }).join('<br>');
                } else {
                    content.textContent = 'No data yet';
                }
            });
        }

        function updateStatus(status) {
            statusElement.className = `status-badge ${status.connected ? 'connected' : 'disconnected'}`;
            statusElement.textContent = `${status.connected ? 'Connected' : 'Disconnected'}`;
        }

        function updateLastRefresh() {
            const now = new Date();
            lastRefreshElement.textContent = `Last Refresh: ${now.toLocaleTimeString()}`;
        }

        async function fetchData() {
            try {
                const response = await fetch('/api/sensors');
                const data = await response.json();
                updateDashboard(data);
            } catch (error) {
                console.error('Error fetching sensor data:', error);
            }

            try {
                const response = await fetch('/api/status');
                const status = await response.json();
                updateStatus(status);
            } catch (error) {
                console.error('Error fetching status:', error);
            }

            updateLastRefresh();
        }

        setInterval(fetchData, 1000);
        fetchData(); // Initial fetch
    </script>
</body>
</html>
''')

@app.route("/api/sensors")
def api_sensors():
    return jsonify(sensors.get_latest())

@app.route("/api/status")
def api_status():
    return jsonify({"connected": connected})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
