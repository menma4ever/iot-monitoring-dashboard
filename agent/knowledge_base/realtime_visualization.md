# Real-time web visualization: SSE, polling and Chart.js

## Option 1: polling (simplest)
The browser calls `fetch('/api/latest')` every 1-2 s with `setInterval`. Easy to test and works everywhere, but adds latency and requests.

## Option 2: Server-Sent Events (SSE)
One long HTTP response with `Content-Type: text/event-stream`; the server pushes lines `data: <json>\n\n`.
```python
from flask import Response, stream_with_context
import json, queue

@app.get("/stream")
def stream():
    q = broker.subscribe()                 # per-client queue.Queue
    def gen():
        try:
            while True:
                try:
                    msg = q.get(timeout=15)
                    yield f"data: {json.dumps(msg)}\n\n"
                except queue.Empty:
                    yield ": keep-alive\n\n"   # comment line keeps proxies from closing the connection
        finally:
            broker.unsubscribe(q)
    return Response(stream_with_context(gen()), mimetype="text/event-stream",
                    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
```
Browser side: `const es = new EventSource('/stream'); es.onmessage = e => update(JSON.parse(e.data));`.
EventSource reconnects automatically. SSE is one-way (server -> browser); WebSockets are only needed for two-way traffic.

## Chart.js live line chart
```javascript
const chart = new Chart(document.getElementById('thermo'), {
  type: 'line',
  data: { labels: [], datasets: [{ label: 'Temperature (°C)', data: [], tension: 0.2 }] },
  options: { animation: false, responsive: true, scales: { y: { beginAtZero: false } } }
});
function addPoint(label, value, max = 50) {
  chart.data.labels.push(label);
  chart.data.datasets[0].data.push(value);
  if (chart.data.labels.length > max) { chart.data.labels.shift(); chart.data.datasets[0].data.shift(); }
  chart.update('none');               // 'none' skips animation, cheap for frequent updates
}
```
Keep a fixed window (e.g. 50 points). `animation: false` and `update('none')` keep CPU low.

## Choosing widgets per sensor
- thermo (temperature/humidity): line chart over time.
- distance: line chart or a horizontal bar gauge.
- knob (0-1023 analog): gauge or progress bar, show percentage `value/1023*100`.
- movement (PIR 0/1): status badge that turns red on motion, plus last-motion time.
- buttons: indicator lights for each button state.

## Testing the stream
With the Flask test client: `resp = client.get('/stream', buffered=False)`; read the first chunk from `resp.response` and
check it starts with `data:` or `:`. Or test the generator/formatting function directly to avoid an infinite stream.
