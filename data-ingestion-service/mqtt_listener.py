import json
import logging
import threading
from datetime import datetime

import paho.mqtt.client as mqtt
import requests

from anomaly import AnomalyDetector
from config import (
    EMQX_HOST,
    EMQX_PORT,
    MQTT_QOS,
    MQTT_TOPIC,
    REGISTRATION_SERVICE_URL,
)
from storage import TelemetryStorage

logger = logging.getLogger(__name__)


class MQTTListener:
    def __init__(self, storage: TelemetryStorage, detector: AnomalyDetector):
        self._storage = storage
        self._detector = detector
        self._client = mqtt.Client("DataIngestionService")
        self._client.on_connect = self._on_connect
        self._client.on_message = self._on_message
        self._thread: threading.Thread | None = None

    def _on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            logger.info("Connected to EMQX broker.")
            client.subscribe(MQTT_TOPIC, qos=MQTT_QOS)
            logger.info(f"Subscribed to '{MQTT_TOPIC}'.")
        else:
            logger.error(f"MQTT connection failed. RC: {rc}")

    def _on_message(self, client, userdata, message):
        payload = message.payload.decode()
        try:
            data = json.loads(payload)
            device_id = data.get("deviceId")
            readings = data.get("readings")
            timestamp = data.get("timestamp", datetime.utcnow().timestamp())

            if not device_id or not readings:
                logger.warning(f"Malformed payload: {payload}")
                return

            is_anomaly = self._detector.check(device_id, readings)
            if is_anomaly:
                logger.warning(f"ANOMALY for {device_id}")

            self._storage.write_telemetry(
                device_id, readings, timestamp, is_anomaly
            )
            self._send_heartbeat(device_id)
        except Exception as e:
            logger.error(f"Error processing MQTT message: {e}")

    def _send_heartbeat(self, device_id: str):
        try:
            requests.post(
                f"{REGISTRATION_SERVICE_URL}/v1/device/{device_id}/heartbeat",
                timeout=2,
            )
        except Exception as e:
            logger.debug(f"Heartbeat failed for {device_id}: {e}")

    def start(self):
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _run(self):
        try:
            logger.info(f"Connecting to EMQX at {EMQX_HOST}:{EMQX_PORT}...")
            self._client.connect(EMQX_HOST, EMQX_PORT, 60)
            self._client.loop_forever()
        except Exception as e:
            logger.critical(f"Could not connect to EMQX: {e}")

    @property
    def is_connected(self) -> bool:
        return self._client.is_connected()
