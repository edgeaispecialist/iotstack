import logging

from fastapi import FastAPI

from config import HOST, PORT
from database import init_db
from routes import router

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Device Registration Service")
app.include_router(router)


@app.on_event("startup")
def startup_event():
    init_db()
    logger.info("Device Registration Service started. Database initialized.")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=HOST, port=PORT)
