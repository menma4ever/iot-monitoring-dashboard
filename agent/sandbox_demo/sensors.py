import json

def parse_payload(raw: bytes):
    text = raw.decode("utf-8", errors="replace").strip()
    if not text:
        raise ValueError("Empty payload received")
    try:
        value = json.loads(text)
        return value if isinstance(value, dict) else {"value": value}
    except json.JSONDecodeError:
        return {"raw": text}

def sensor_name(topic: str) -> str:
    return topic.split('/')[-1]
