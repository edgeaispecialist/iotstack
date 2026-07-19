import logging

from fastapi import FastAPI

from database import init_db
from mqtt_listener import ShadowMQTTListener
from routes import router

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Device Shadow Service")
app.include_router(router)

listener = ShadowMQTTListener()


@app.on_event("startup")
async def startup_event():
    init_db()
    listener.start()
    logger.info("Device Shadow Service started.")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
