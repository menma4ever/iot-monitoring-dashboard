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
    <title>IoT Monitoring Dashboard</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 20px; }
        .card { border: 1px solid #ccc; padding: 10px; margin-bottom: 10px; border-radius: 5px; }
        .card-title { font-weight: bold; }
        .card-content { margin-top: 5px; }
        .status { margin-top: 20px; font-weight: bold; }
    </style>
</head>
<body>
    <h1>IoT Monitoring Dashboard</h1>
    <div id="dashboard">
        {% for topic in topics %}
        <div class="card" id="{{ topic.replace('/', '-') }}">
            <div class="card-title">{{ topic }}</div>
            <div class="card-content">No data yet</div>
        </div>
        {% endfor %}
    </div>
    <div class="status" id="status">MQTT Status: Disconnected</div>

    <script>
        const topics = {{ topics|tojson }};
        const dashboard = document.getElementById('dashboard');
        const statusElement = document.getElementById('status');

        function updateDashboard(data) {
            topics.forEach(topic => {
                const card = document.getElementById(topic.replace('/', '-'));
                const content = card.querySelector('.card-content');
                if (data[topic]) {
                    content.innerHTML = Object.entries(data[topic]).map(([key, value]) => `${key}: ${value}`).join('<br>');
                } else {
                    content.textContent = 'No data yet';
                }
            });
        }

        function updateStatus(status) {
            statusElement.textContent = `MQTT Status: ${status.connected ? 'Connected' : 'Disconnected'}`;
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
        }

        setInterval(fetchData, 1000);
        fetchData(); // Initial fetch
    </script>
</body>
</html>
''', topics=sensors.TOPICS)

@app.route("/api/sensors")
def api_sensors():
    return jsonify(sensors.get_latest())

@app.route("/api/status")
def api_status():
    return jsonify({"connected": connected})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
