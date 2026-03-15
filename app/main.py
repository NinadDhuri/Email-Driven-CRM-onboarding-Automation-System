from fastapi import FastAPI
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy import select
from starlette.responses import Response

from app.api.routes import router
from app.core.config import get_settings
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.models.entities import Agent


settings = get_settings()
app = FastAPI(title=settings.app_name)
app.include_router(router)


@app.on_event("startup")
def on_startup() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        has_agents = db.execute(select(Agent.id)).first()
        if not has_agents:
            db.add_all(
                [
                    Agent(name="Ops Agent 1", email="ops1@example.com"),
                    Agent(name="Ops Agent 2", email="ops2@example.com"),
                    Agent(name="Ops Agent 3", email="ops3@example.com"),
                ]
            )
            db.commit()
    finally:
        db.close()


@app.get("/health")
def healthcheck() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/metrics")
def metrics() -> Response:
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)
