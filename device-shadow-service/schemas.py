from datetime import datetime
from typing import Any

from pydantic import BaseModel


class ShadowState(BaseModel):
    reported: dict[str, Any] = {}
    desired: dict[str, Any] = {}


class ShadowResponse(BaseModel):
    device_id: str
    reported: dict[str, Any]
    desired: dict[str, Any]
    delta: dict[str, Any]
    version: int
    reported_at: datetime | None = None
    desired_at: datetime | None = None


class UpdateDesiredRequest(BaseModel):
    desired: dict[str, Any]


class UpdateReportedRequest(BaseModel):
    reported: dict[str, Any]


class DeltaMessage(BaseModel):
    device_id: str
    delta: dict[str, Any]
    version: int
