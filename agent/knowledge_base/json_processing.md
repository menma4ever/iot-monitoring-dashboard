# JSON processing in Python

## Parsing and serializing
`json.loads(text)` parses a str/bytes into Python objects; `json.dumps(obj)` serializes. `json.load(f)` / `json.dump(obj, f, indent=2)` work on files.
Mapping: object->dict, array->list, string->str, number->int/float, true/false->True/False, null->None.

## Robust parsing of sensor payloads
MQTT payloads may be JSON (`{"temperature": 23.5, "humidity": 41}`) or a bare number (`512`). Parse defensively:
```python
import json

def parse_payload(raw: bytes):
    text = raw.decode("utf-8", errors="replace").strip()
    try:
        return json.loads(text)          # handles objects, arrays and bare numbers like "512"
    except json.JSONDecodeError:
        return {"raw": text}             # never crash the MQTT thread on bad input
```
`json.loads("512")` returns the int 512, `json.loads("23.5")` returns 23.5, `json.loads("true")` returns True.
Normalize to a dict before storing, e.g. `value if isinstance(value, dict) else {"value": value}`.

## Validation
Check types explicitly: `isinstance(data.get("temperature"), (int, float))`. Reject or flag NaN/inf with `math.isfinite`.
`json.dumps(float("nan"))` produces `NaN`, which is invalid JSON for browsers; use `allow_nan=False` to catch it.

## Timestamps
JSON has no datetime type. Store ISO 8601 strings (`datetime.now(timezone.utc).isoformat()`) or epoch seconds (`time.time()`).
Chart.js time axes accept epoch milliseconds directly.

## Custom encoding
For objects that are not JSON serializable, pass `default=str` or write a function: `json.dumps(obj, default=lambda o: o.isoformat())`.
Flask's `jsonify` handles dicts/lists; convert dataclasses with `dataclasses.asdict()` first.
