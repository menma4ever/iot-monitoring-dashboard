# MQTT communication in Python with paho-mqtt 2.x

## Installing and the 2.x callback API
Install with `pip install "paho-mqtt>=2.0"`. Version 2 requires choosing a callback API version when creating the client:
`client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="dashboard")`.
With VERSION2 the signatures are `on_connect(client, userdata, flags, reason_code, properties)` and
`on_message(client, userdata, msg)`, and `on_disconnect(client, userdata, flags, reason_code, properties)`.
`reason_code` is a ReasonCode object; check success with `reason_code == 0` or `not reason_code.is_failure`.

## Connecting to the broker and subscribing
```python
import paho.mqtt.client as mqtt
BROKER, PORT = "192.168.232.253", 1883
TOPICS = ["arduino/thermo", "arduino/distance", "arduino/knob", "arduino/movement", "arduino/buttons"]

def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code == 0:
        client.subscribe([(t, 0) for t in TOPICS])   # subscribe inside on_connect so it re-subscribes after reconnect

def on_message(client, userdata, msg):
    payload = msg.payload.decode("utf-8", errors="replace")
    print(msg.topic, payload)

client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
client.on_connect = on_connect
client.on_message = on_message
client.connect(BROKER, PORT, keepalive=60)
client.loop_start()   # network loop in a background thread
```
Subscribe in `on_connect`, not after `connect()`, so subscriptions survive automatic reconnects.

## Network loop choices
- `loop_start()` / `loop_stop()`: runs the network loop in its own daemon thread. Best for a Flask app: the web server keeps the main thread.
- `loop_forever()`: blocks the calling thread; use in a standalone subscriber script.
- `connect_async()` + `loop_start()`: does not block or raise if the broker is down at startup; the client keeps retrying.
- `client.reconnect_delay_set(min_delay=1, max_delay=30)` controls the retry backoff.

## Wildcards, QoS and publishing
`arduino/#` matches every subtopic, `arduino/+` matches one level. QoS 0 = at most once (fine for sensor streams), 1 = at least once, 2 = exactly once.
Publish with `client.publish("arduino/cmd", json.dumps({"led": 1}), qos=0, retain=False)`.
A retained message is stored by the broker and delivered immediately to new subscribers.

## Testing MQTT without hardware
Keep message handling in a pure function, e.g. `handle_message(topic: str, payload: bytes, store)`, and call it from `on_message`.
Tests then call `handle_message` directly with fake bytes; no broker is needed. To fake a whole message use
`types.SimpleNamespace(topic="arduino/thermo", payload=b'{"temperature": 23.5}')`.
Use `mosquitto_pub -h 192.168.232.253 -t arduino/knob -m 512` to inject a real test message from a terminal.

## Common pitfalls
- Forgetting `CallbackAPIVersion` raises an error in 2.x (`Unsupported callback API version`).
- Payloads are bytes: always `.decode()` before string parsing.
- Exceptions inside callbacks are swallowed/logged by paho; wrap the body in try/except and log.
- Do not call blocking code inside callbacks; they run on the network thread.
