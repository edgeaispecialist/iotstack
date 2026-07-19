import os

EMQX_HOST = os.getenv("EMQX_HOST", "emqx")
EMQX_PORT = int(os.getenv("EMQX_PORT", 1883))
TELEMETRY_DB_URL = os.getenv("TELEMETRY_DB_URL", "http://influxdb:8086")
INFLUXDB_USER = os.getenv("INFLUXDB_USER", "root")
INFLUXDB_PASSWORD = os.getenv("INFLUXDB_PASSWORD", "password")
INFLUXDB_DB = os.getenv("INFLUXDB_DB", "iot_telemetry")

REGISTRATION_SERVICE_URL = os.getenv(
    "REGISTRATION_SERVICE_URL",
    "http://device-registration-service:8000",
)

HISTORY_WINDOW = 10
Z_SCORE_THRESHOLD = 3.0

MQTT_TOPIC = "device/+/telemetry"
MQTT_QOS = 1
