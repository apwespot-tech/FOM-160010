import os
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import create_engine, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from . import agent_routes, auth, catalog, pantry, shopping, weeks
from .dependencies import Db


def create_app(database_url: str | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncGenerator[None]:
        url = database_url or os.environ.get("DATABASE_URL")
        if not url:
            raise RuntimeError("DATABASE_URL must contain the PostgreSQL DSN")
        engine = create_engine(url, pool_pre_ping=True, hide_parameters=True)
        application.state.session_factory = sessionmaker(engine, expire_on_commit=False)
        try:
            yield
        finally:
            engine.dispose()

    application = FastAPI(
        title="Корзина питания",
        version="0.1.0",
        lifespan=lifespan,
        docs_url="/api/docs",
        redoc_url="/api/redoc",
        openapi_url="/api/openapi.json",
        swagger_ui_oauth2_redirect_url="/api/docs/oauth2-redirect",
    )

    @application.exception_handler(RequestValidationError)
    async def validation_error(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        # Validation responses must not echo credentials or other input values.
        details = [
            {"loc": error["loc"], "msg": error["msg"], "type": error["type"]}
            for error in exc.errors()
        ]
        return JSONResponse(
            {"detail": details}, status_code=status.HTTP_422_UNPROCESSABLE_CONTENT
        )

    @application.get("/api/health", tags=["health"])
    def health(db: Db) -> dict[str, str]:
        try:
            db.execute(select(1))
        except SQLAlchemyError as error:
            raise HTTPException(
                status.HTTP_503_SERVICE_UNAVAILABLE, "База данных недоступна"
            ) from error
        return {"status": "ok"}

    for module in (auth, catalog, pantry, weeks, shopping, agent_routes):
        application.include_router(module.router, prefix="/api")
    return application


app = create_app()
