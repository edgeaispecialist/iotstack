import json
import logging
import threading

import paho.mqtt.client as mqtt

from config import (
    EMQX_HOST,
    EMQX_PORT,
    MQTT_QOS,
    SHADOW_DELTA_TOPIC,
    SHADOW_REPORT_TOPIC,
)
from database import SessionLocal
from repository import ShadowRepository

logger = logging.getLogger(__name__)


class ShadowMQTTListener:
    def __init__(self):
        self._client = mqtt.Client("DeviceShadowService")
        self._client.on_connect = self._on_connect
        self._client.on_message = self._on_message
        self._thread: threading.Thread | None = None

    def _on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            logger.info("Shadow service connected to EMQX.")
            client.subscribe(SHADOW_REPORT_TOPIC, qos=MQTT_QOS)
            logger.info(f"Subscribed to '{SHADOW_REPORT_TOPIC}'.")
        else:
            logger.error(f"MQTT connect failed. RC: {rc}")

    def _on_message(self, client, userdata, message):
        payload = message.payload.decode()
        try:
            data = json.loads(payload)
            device_id = data.get("deviceId")
            reported = data.get("reported")

            if not device_id or not reported:
                logger.warning(f"Malformed shadow report: {payload}")
                return

            db = SessionLocal()
            try:
                repo = ShadowRepository(db)
                shadow = repo.update_reported(device_id, reported)
                delta = repo.get_delta(device_id)

                if delta:
                    self._publish_delta(
                        client, device_id, delta, shadow.version
                    )
            finally:
                db.close()
        except Exception as e:
            logger.error(f"Error processing shadow report: {e}")

    def _publish_delta(self, client, device_id, delta, version):
        topic = SHADOW_DELTA_TOPIC.format(device_id=device_id)
        payload = json.dumps(
            {
                "deviceId": device_id,
                "delta": delta,
                "version": version,
            }
        )
        client.publish(topic, payload, qos=MQTT_QOS)
        logger.info(f"Delta published to {topic} v{version}")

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
