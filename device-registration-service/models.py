from datetime import datetime

from sqlalchemy import Column, DateTime, String

from database import Base


class Device(Base):
    __tablename__ = "devices"
    device_id = Column(String, primary_key=True, index=True)
    device_type = Column(String, nullable=False)
    firmware_version = Column(String, nullable=False)
    mqtt_username = Column(String, unique=True, nullable=False)
    mqtt_token_hash = Column(String, nullable=False)
    status = Column(String, default="active", nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    last_seen = Column(DateTime, nullable=True)
