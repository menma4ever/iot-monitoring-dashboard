"""Publish realistic fake Arduino data (plus some malformed messages).

Usage: python tools/fake_publisher.py [--host localhost] [--port 1883] [--interval 1] [--count 0]
"""
import argparse
import json
import math
import random
import time

import paho.mqtt.client as mqtt


def fake_messages(i):
    """Payload shapes match what the real Arduino publishes on the class broker."""
    return {
        "arduino/thermo": {"temperature": round(23 + 2 * math.sin(i / 10) + random.uniform(-0.2, 0.2), 2),
                           "humidity": round(38.5 + random.uniform(-3, 3), 1)},
        "arduino/distance": {"distance_mm": random.randint(50, 1200)},
        "arduino/knob": {"value": random.randint(0, 100), "pressed": random.random() < 0.1},
        "arduino/movement": {"x": round(random.uniform(-0.02, 0.02), 3), "y": round(random.uniform(-0.02, 0.02), 3),
                             "z": round(1 + random.uniform(-0.02, 0.02), 3),
                             "pitch": round(random.uniform(-2, 2), 2), "roll": round(random.uniform(-2, 2), 2),
                             "yaw": 0},
        "arduino/buttons": {"A": random.random() < 0.1, "B": random.random() < 0.1, "C": random.random() < 0.1},
    }


MALFORMED = [
    ("arduino/thermo", b"not json at all"),
    ("arduino/distance", b"{\"distance\": "),
    ("arduino/knob", b"[]"),
    ("arduino/unknown", b"{\"x\": 1}"),
]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--host", default="localhost")
    p.add_argument("--port", type=int, default=1883)
    p.add_argument("--interval", type=float, default=1.0)
    p.add_argument("--count", type=int, default=0, help="rounds to send (0 = forever)")
    a = p.parse_args()

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="fake-arduino-%d" % int(time.time()))
    client.connect(a.host, a.port, keepalive=30)
    client.loop_start()
    i = 0
    try:
        while a.count == 0 or i < a.count:
            for topic, data in fake_messages(i).items():
                client.publish(topic, json.dumps(data))
            if i % 10 == 5:  # sprinkle in a bad message now and then
                topic, raw = random.choice(MALFORMED)
                client.publish(topic, raw)
                print("sent malformed:", topic, raw)
            print("round", i, "sent")
            i += 1
            time.sleep(a.interval)
    except KeyboardInterrupt:
        pass
    finally:
        client.loop_stop()
        client.disconnect()


if __name__ == "__main__":
    main()
