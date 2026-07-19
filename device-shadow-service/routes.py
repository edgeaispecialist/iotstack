from fastapi import APIRouter, HTTPException

from database import SessionLocal
from repository import ShadowRepository
from schemas import (
    ShadowResponse,
    UpdateDesiredRequest,
    UpdateReportedRequest,
)

router = APIRouter()


def _to_response(shadow) -> ShadowResponse:
    from repository import _compute_delta

    return ShadowResponse(
        device_id=shadow.device_id,
        reported=shadow.reported,
        desired=shadow.desired,
        delta=_compute_delta(shadow.reported, shadow.desired),
        version=shadow.version,
        reported_at=shadow.reported_at,
        desired_at=shadow.desired_at,
    )


@router.get("/health")
def health_check():
    return {"status": "OK", "service": "Device Shadow"}


@router.get("/v1/device/{device_id}/shadow")
def get_shadow(device_id: str):
    db = SessionLocal()
    try:
        repo = ShadowRepository(db)
        shadow = repo.get_or_create(device_id)
        return _to_response(shadow)
    finally:
        db.close()


@router.patch("/v1/device/{device_id}/shadow/desired")
def update_desired(device_id: str, req: UpdateDesiredRequest):
    db = SessionLocal()
    try:
        repo = ShadowRepository(db)
        shadow = repo.update_desired(device_id, req.desired)
        return _to_response(shadow)
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=500, detail="Failed to update desired"
        ) from e
    finally:
        db.close()


@router.delete("/v1/device/{device_id}/shadow/desired")
def clear_desired(device_id: str):
    db = SessionLocal()
    try:
        repo = ShadowRepository(db)
        shadow = repo.clear_desired(device_id)
        if not shadow:
            raise HTTPException(status_code=404, detail="Shadow not found")
        return _to_response(shadow)
    except HTTPException:
        raise
    finally:
        db.close()


@router.post("/v1/device/{device_id}/shadow/reported")
def update_reported(device_id: str, req: UpdateReportedRequest):
    db = SessionLocal()
    try:
        repo = ShadowRepository(db)
        shadow = repo.update_reported(device_id, req.reported)
        return _to_response(shadow)
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=500, detail="Failed to update reported"
        ) from e
    finally:
        db.close()
