from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse


class AppError(Exception):
    """Domain/application error rendered in a consistent JSON envelope."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: Any | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details


def not_found(entity: str = "Запись") -> AppError:
    return AppError(status.HTTP_404_NOT_FOUND, "not_found", f"{entity} не найдена")


def bad_request(code: str, message: str, details: Any | None = None) -> AppError:
    return AppError(status.HTTP_422_UNPROCESSABLE_CONTENT, code, message, details)


def conflict(code: str, message: str, details: Any | None = None) -> AppError:
    return AppError(status.HTTP_409_CONFLICT, code, message, details)


def unauthorized(message: str = "Требуется авторизация") -> AppError:
    return AppError(
        status.HTTP_401_UNAUTHORIZED,
        "not_authenticated",
        message,
    )


def _loc_to_field(loc: tuple[Any, ...]) -> str:
    parts = [str(p) for p in loc if p not in ("body", "query", "path")]
    return ".".join(parts) if parts else "request"


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "details": exc.details,
                }
            },
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        _: Request, exc: RequestValidationError
    ) -> JSONResponse:
        errors = []
        for err in exc.errors():
            errors.append(
                {
                    "field": _loc_to_field(tuple(err.get("loc", ()))),
                    "message": err.get("msg", "Некорректное значение"),
                    "type": err.get("type", "value_error"),
                }
            )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={
                "error": {
                    "code": "validation_error",
                    "message": "Проверьте правильность заполнения полей",
                    "details": errors,
                }
            },
        )
