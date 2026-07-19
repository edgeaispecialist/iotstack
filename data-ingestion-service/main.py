import logging

from fastapi import FastAPI

from anomaly import AnomalyDetector
from mqtt_listener import MQTTListener
from routes import init_routes
from storage import TelemetryStorage

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Data Ingestion Service")

storage = TelemetryStorage()
detector = AnomalyDetector()
listener = MQTTListener(storage, detector)

init_routes(storage, listener)


@app.on_event("startup")
async def startup_event():
    listener.start()
    logger.info("Data Ingestion Service started.")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
