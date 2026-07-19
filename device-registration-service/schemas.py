from datetime import datetime

from pydantic import BaseModel


class DeviceRegistration(BaseModel):
    device_type: str
    firmware_version: str


class DeviceCredentials(BaseModel):
    """Returned only once on registration or rotation."""

    device_id: str
    mqtt_username: str
    mqtt_token: str


class DeviceResponse(BaseModel):
    device_id: str
    device_type: str
    firmware_version: str
    mqtt_username: str
    status: str
    created_at: datetime
    last_seen: datetime | None = None


class DeviceSummary(BaseModel):
    device_id: str
    device_type: str
    status: str
    last_seen: datetime | None = None


class VerifyRequest(BaseModel):
    """EMQX HTTP Auth payload."""

    username: str
    password: str
    clientid: str | None = None


class VerifyResponse(BaseModel):
    result: str
    device_id: str | None = None
