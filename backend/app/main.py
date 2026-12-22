"""CircuitProof FastAPI Entrypoint."""

from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import auth_router, router
from app.core.config import get_settings
from app.database.session import SessionLocal, init_db
from app.services.catalog_service import seed_reference_data
from app.core.config import get_settings


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    if settings.app_env.lower() == "production":
        from alembic import command
        from alembic.config import Config
        migration_config = Config(str(__import__("pathlib").Path(__file__).resolve().parents[1] / "alembic.ini"))
        command.upgrade(migration_config, "head")
    else:
        init_db()
    db = SessionLocal()
    try:
        seed_reference_data(db)
    finally:
        db.close()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    settings.validate_production()
    app = FastAPI(
        title="CircuitProof API",
        version=settings.app_version,
        description=(
            "Autonomous Electrical Engineering Design, Optimization and Proof-Carrying Verification Platform."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(router)
    app.include_router(auth_router)

    @app.get("/health", tags=["system"])
    def health():
        return {"status": "ok", "service": "circuitproof-backend"}

    @app.get("/ready", tags=["system"])
    def ready():
        # A readiness probe must verify the configured database, not just that
        # the Python process is alive.
        from sqlalchemy import text
        db = SessionLocal()
        try:
            db.execute(text("SELECT 1"))
        except Exception as exc:
            raise HTTPException(status_code=503, detail="database unavailable") from exc
        finally:
            db.close()
        return {"status": "ready", "service": "circuitproof-backend"}

    return app


app = create_app()
