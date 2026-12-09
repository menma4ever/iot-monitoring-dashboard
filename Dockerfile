FROM python:3.12-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 MQTT_HOST=192.168.232.253 MQTT_PORT=1883
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY dashboard ./dashboard
COPY tools ./tools
EXPOSE 5000
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request;urllib.request.urlopen('http://localhost:5000/health')" || exit 1
CMD ["waitress-serve", "--host=0.0.0.0", "--port=5000", "--threads=8", "--call", "dashboard.app:create_app"]
