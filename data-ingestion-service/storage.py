import logging
from datetime import datetime

from influxdb import InfluxDBClient

from config import (
    INFLUXDB_DB,
    INFLUXDB_PASSWORD,
    INFLUXDB_USER,
    TELEMETRY_DB_URL,
)

logger = logging.getLogger(__name__)


class TelemetryStorage:
    def __init__(self):
        self._client: InfluxDBClient | None = None
        self._connect()

    def _connect(self):
        try:
            host = (
                TELEMETRY_DB_URL.split("://")[1].split(":")[0]
                if "://" in TELEMETRY_DB_URL
                else "influxdb"
            )
            self._client = InfluxDBClient(
                host=host,
                port=8086,
                username=INFLUXDB_USER,
                password=INFLUXDB_PASSWORD,
                database=INFLUXDB_DB,
            )
            self._client.create_database(INFLUXDB_DB)
            logger.info("InfluxDB client initialized.")
        except Exception as e:
            logger.error(f"Failed to initialize InfluxDB client: {e}")
            self._client = None

    @property
    def is_available(self) -> bool:
        return self._client is not None

    def write_telemetry(
        self,
        device_id: str,
        readings: dict[str, float],
        timestamp: float,
        is_anomaly: bool,
    ):
        if not self._client:
            return

        tag_value = "true" if is_anomaly else "false"
        fields = dict(readings)
        fields["anomaly_flag"] = tag_value

        point = {
            "measurement": "telemetry",
            "time": datetime.fromtimestamp(timestamp),
            "tags": {"device_id": device_id, "is_anomaly": tag_value},
            "fields": fields,
        }
        try:
            self._client.write_points([point])
            logger.info(
                f"Telemetry recorded for {device_id}. Anomaly: {tag_value}"
            )
        except Exception as e:
            logger.error(f"Failed to write to InfluxDB: {e}")

    def get_latest(self, device_id: str) -> dict | None:
        if not self._client:
            return None

        query = (
            f'SELECT * FROM telemetry WHERE "device_id" = '
            f"'{device_id}' ORDER BY time DESC LIMIT 1"
        )
        result = self._client.query(query)
        points = list(result.get_points())
        return points[0] if points else None
