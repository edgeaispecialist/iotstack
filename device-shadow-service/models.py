from datetime import datetime

from sqlalchemy import (
    Column,
    DateTime,
    Integer,
    String,
)
from sqlalchemy.dialects.postgresql import JSONB

from database import Base


class DeviceShadow(Base):
    __tablename__ = "device_shadows"

    device_id = Column(String, primary_key=True, index=True)
    reported = Column(JSONB, nullable=False, default=dict)
    desired = Column(JSONB, nullable=False, default=dict)
    version = Column(Integer, nullable=False, default=0)
    reported_at = Column(DateTime, nullable=True)
    desired_at = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, nullable=False)
