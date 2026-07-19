import logging
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from models import DeviceShadow

logger = logging.getLogger(__name__)


def _compute_delta(
    reported: dict[str, Any], desired: dict[str, Any]
) -> dict[str, Any]:
    """Compute the delta between desired and reported state.
    Returns keys in desired that differ from reported."""
    delta = {}
    for key, value in desired.items():
        if key not in reported or reported[key] != value:
            delta[key] = value
    return delta


class ShadowRepository:
    def __init__(self, db: Session):
        self._db = db

    def get_or_create(self, device_id: str) -> DeviceShadow:
        shadow = (
            self._db.query(DeviceShadow)
            .filter(DeviceShadow.device_id == device_id)
            .first()
        )
        if not shadow:
            shadow = DeviceShadow(
                device_id=device_id,
                reported={},
                desired={},
                version=0,
            )
            self._db.add(shadow)
            self._db.commit()
            self._db.refresh(shadow)
        return shadow

    def get(self, device_id: str) -> DeviceShadow | None:
        return (
            self._db.query(DeviceShadow)
            .filter(DeviceShadow.device_id == device_id)
            .first()
        )

    def update_reported(
        self, device_id: str, reported: dict[str, Any]
    ) -> DeviceShadow:
        shadow = self.get_or_create(device_id)
        shadow.reported = reported
        shadow.reported_at = datetime.utcnow()
        shadow.version += 1
        shadow.updated_at = datetime.utcnow()
        self._db.commit()
        self._db.refresh(shadow)
        logger.info(
            f"Shadow reported updated for {device_id} v{shadow.version}"
        )
        return shadow

    def update_desired(
        self, device_id: str, desired: dict[str, Any]
    ) -> DeviceShadow:
        shadow = self.get_or_create(device_id)
        shadow.desired = desired
        shadow.desired_at = datetime.utcnow()
        shadow.version += 1
        shadow.updated_at = datetime.utcnow()
        self._db.commit()
        self._db.refresh(shadow)
        logger.info(
            f"Shadow desired updated for {device_id} v{shadow.version}"
        )
        return shadow

    def clear_desired(self, device_id: str) -> DeviceShadow | None:
        shadow = self.get(device_id)
        if not shadow:
            return None
        shadow.desired = {}
        shadow.desired_at = None
        shadow.version += 1
        shadow.updated_at = datetime.utcnow()
        self._db.commit()
        self._db.refresh(shadow)
        return shadow

    def get_delta(self, device_id: str) -> dict[str, Any]:
        shadow = self.get_or_create(device_id)
        return _compute_delta(shadow.reported, shadow.desired)
