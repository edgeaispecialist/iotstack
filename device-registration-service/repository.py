import logging
import uuid
from datetime import datetime

from security import generate_token, hash_token, verify_token
from sqlalchemy.orm import Session

from models import Device

logger = logging.getLogger(__name__)


class DeviceRepository:
    def __init__(self, db: Session):
        self._db = db

    def create(
        self, device_type: str, firmware_version: str
    ) -> tuple[Device, str]:
        """Create a device. Returns (device, plaintext_token).
        Token is only returned once."""
        device_id = str(uuid.uuid4())
        mqtt_username = f"device_{device_id[:8]}"
        plain_token = generate_token()

        device = Device(
            device_id=device_id,
            device_type=device_type,
            firmware_version=firmware_version,
            mqtt_username=mqtt_username,
            mqtt_token_hash=hash_token(plain_token),
            status="active",
        )
        self._db.add(device)
        self._db.commit()
        self._db.refresh(device)
        logger.info(f"Device registered: {device_id}")
        return device, plain_token

    def get_by_id(self, device_id: str) -> Device | None:
        return (
            self._db.query(Device)
            .filter(Device.device_id == device_id)
            .first()
        )

    def get_by_username(self, username: str) -> Device | None:
        return (
            self._db.query(Device)
            .filter(Device.mqtt_username == username)
            .first()
        )

    def list_all(self) -> list[Device]:
        return self._db.query(Device).all()

    def verify_credentials(
        self, username: str, password: str
    ) -> Device | None:
        """Verify MQTT credentials. Called by EMQX HTTP Auth."""
        device = self.get_by_username(username)
        if not device:
            return None
        if device.status != "active":
            return None
        if not verify_token(password, device.mqtt_token_hash):
            return None
        return device

    def rotate_token(self, device_id: str) -> tuple[Device, str] | None:
        """Generate a new token. Returns (device, new_plaintext_token)."""
        device = self.get_by_id(device_id)
        if not device:
            return None
        plain_token = generate_token()
        device.mqtt_token_hash = hash_token(plain_token)
        self._db.commit()
        self._db.refresh(device)
        logger.info(f"Token rotated for device: {device_id}")
        return device, plain_token

    def update_last_seen(self, device_id: str):
        """Update last_seen timestamp for a device."""
        device = self.get_by_id(device_id)
        if device:
            device.last_seen = datetime.utcnow()
            self._db.commit()
