from fastapi import APIRouter, HTTPException

from database import SessionLocal
from repository import DeviceRepository
from schemas import (
    DeviceCredentials,
    DeviceRegistration,
    DeviceResponse,
    DeviceSummary,
    VerifyRequest,
    VerifyResponse,
)

router = APIRouter()


@router.get("/health")
def health_check():
    return {"status": "OK", "service": "Device Registration"}


@router.post("/v1/register", response_model=DeviceCredentials)
def register_device(device: DeviceRegistration):
    """Register a new device. Returns MQTT credentials once."""
    db = SessionLocal()
    try:
        repo = DeviceRepository(db)
        device_record, plain_token = repo.create(
            device.device_type, device.firmware_version
        )
        return DeviceCredentials(
            device_id=device_record.device_id,
            mqtt_username=device_record.mqtt_username,
            mqtt_token=plain_token,
        )
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Device registration failed",
        ) from e
    finally:
        db.close()


@router.post("/v1/verify", response_model=VerifyResponse)
def verify_device(req: VerifyRequest):
    """EMQX HTTP Auth endpoint. Returns 200 if credentials valid."""
    db = SessionLocal()
    try:
        repo = DeviceRepository(db)
        device = repo.verify_credentials(req.username, req.password)
        if not device:
            raise HTTPException(status_code=403, detail="Invalid credentials")
        return VerifyResponse(result="allow", device_id=device.device_id)
    finally:
        db.close()


@router.get("/v1/device/{device_id}", response_model=DeviceResponse)
def get_device(device_id: str):
    db = SessionLocal()
    try:
        repo = DeviceRepository(db)
        device = repo.get_by_id(device_id)
        if not device:
            raise HTTPException(status_code=404, detail="Device not found")
        return device
    finally:
        db.close()


@router.get("/v1/devices", response_model=list[DeviceSummary])
def list_devices():
    db = SessionLocal()
    try:
        repo = DeviceRepository(db)
        return repo.list_all()
    finally:
        db.close()


@router.post(
    "/v1/device/{device_id}/rotate-token",
    response_model=DeviceCredentials,
)
def rotate_token(device_id: str):
    """Rotate MQTT token. New token returned once."""
    db = SessionLocal()
    try:
        repo = DeviceRepository(db)
        result = repo.rotate_token(device_id)
        if not result:
            raise HTTPException(status_code=404, detail="Device not found")
        device, plain_token = result
        return DeviceCredentials(
            device_id=device.device_id,
            mqtt_username=device.mqtt_username,
            mqtt_token=plain_token,
        )
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=500, detail="Token rotation failed"
        ) from e
    finally:
        db.close()


@router.patch("/v1/device/{device_id}/status")
def update_device_status(device_id: str, status: str):
    """Update device status (active, suspended, revoked)."""
    db = SessionLocal()
    try:
        repo = DeviceRepository(db)
        device = repo.get_by_id(device_id)
        if not device:
            raise HTTPException(status_code=404, detail="Device not found")
        device.status = status
        db.commit()
        return {"device_id": device_id, "status": status}
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=500, detail="Status update failed"
        ) from e
    finally:
        db.close()


@router.post("/v1/device/{device_id}/heartbeat")
def device_heartbeat(device_id: str):
    """Update last_seen timestamp. Called by ingestion service."""
    db = SessionLocal()
    try:
        repo = DeviceRepository(db)
        device = repo.get_by_id(device_id)
        if not device:
            raise HTTPException(status_code=404, detail="Device not found")
        repo.update_last_seen(device_id)
        return {"device_id": device_id, "last_seen": "updated"}
    finally:
        db.close()
