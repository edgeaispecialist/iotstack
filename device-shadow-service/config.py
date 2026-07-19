import os

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://user:password@localhost:5432/iot_metadata",
)
EMQX_HOST = os.getenv("EMQX_HOST", "emqx")
EMQX_PORT = int(os.getenv("EMQX_PORT", 1883))
MQTT_QOS = 1

SHADOW_REPORT_TOPIC = "device/+/shadow/report"
SHADOW_DELTA_TOPIC = "device/{device_id}/shadow/delta"
