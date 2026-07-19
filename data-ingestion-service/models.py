from pydantic import BaseModel


class TelemetryPayload(BaseModel):
    deviceId: str
    readings: dict[str, float]
    timestamp: float | None = None


class TelemetryPoint(BaseModel):
    device_id: str
    readings: dict[str, float]
    timestamp: float
    is_anomaly: bool
