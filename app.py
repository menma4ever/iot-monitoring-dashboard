from flask import Flask, jsonify
import sensors

app = Flask(__name__)

@app.route("/")
def index():
    return "IoT Monitoring Dashboard"

@app.route("/api/sensors")
def api_sensors():
    return jsonify(sensors.get_latest())

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
