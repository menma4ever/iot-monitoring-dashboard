from flask import Flask, jsonify
import sensors
import paho.mqtt.client as mqtt
from paho.mqtt.client import CallbackAPIVersion

app = Flask(__name__)

mqtt_client = mqtt.Client(client_id="", clean_session=True, userdata=None, protocol=mqtt.MQTTv311, transport="tcp", reconnect_on_failure=True, callback_api_version=CallbackAPIVersion.VERSION2)
mqtt_client.connect_async(host="192.168.232.253", port=1883, keepalive=60)
mqtt_client.loop_start()

connected = False

def on_connect(client, userdata, flags, rc):
    global connected
    connected = True
    for topic in sensors.TOPICS:
        client.subscribe(topic)

def on_message(client, userdata, msg):
    sensors.update(msg.topic, msg.payload)

def on_disconnect(client, userdata, rc):
    global connected
    connected = False

mqtt_client.on_connect = on_connect
mqtt_client.on_message = on_message
mqtt_client.on_disconnect = on_disconnect

@app.route("/")
def index():
    return "IoT Monitoring Dashboard"

@app.route("/api/sensors")
def api_sensors():
    return jsonify(sensors.get_latest())

@app.route("/api/status")
def api_status():
    return jsonify({"connected": connected})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
