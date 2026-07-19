from fastapi import APIRouter, HTTPException

from mqtt_listener import MQTTListener
from storage import TelemetryStorage

router = APIRouter()


def init_routes(storage: TelemetryStorage, listener: MQTTListener):
    @router.get("/health")
    def health_check():
        return {
            "status": "OK",
            "service": "Data Ingestion",
            "mqtt_connected": listener.is_connected,
            "influxdb_available": storage.is_available,
        }

    @router.get("/v1/telemetry/{device_id}/latest")
    def get_latest_telemetry(device_id: str):
        if not storage.is_available:
            raise HTTPException(
                status_code=503, detail="InfluxDB not available"
            )
        point = storage.get_latest(device_id)
        if not point:
            raise HTTPException(
                status_code=404, detail="No telemetry found for device"
            )
        return point
