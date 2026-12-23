"""Local chat inference. Only the server selects the endpoint and model."""

import json
import os
from http.client import HTTPConnection, HTTPSConnection
from http.client import HTTPException as HTTPError
from threading import BoundedSemaphore
from typing import Any, Literal
from urllib.parse import urlsplit

from fastapi import HTTPException
from pydantic import BaseModel

_MAX_RESPONSE_BYTES = 512 * 1024
_INFERENCE_SLOTS = BoundedSemaphore(2)


class ModelStatus(BaseModel):
    model: str
    status: Literal["ready", "missing", "offline"]


def model_name() -> str:
    return os.getenv("OLLAMA_MODEL", "").strip() or "qwen3:4b"


def _timeout() -> int:
    try:
        return max(1, min(120, int(os.getenv("OLLAMA_TIMEOUT_SECONDS", "90"))))
    except ValueError:
        return 90


def invalid_response() -> HTTPException:
    return HTTPException(
        502,
        "Не удалось проверить ответ модели. Повторите подбор или измените пожелания.",
    )


def _request(
    path: str, *, timeout: int, body: dict[str, Any] | None = None
) -> dict[str, Any]:
    try:
        url = urlsplit(os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434"))
        if (
            url.scheme not in ("http", "https")
            or not url.hostname
            or url.username
            or url.query
            or url.fragment
        ):
            raise ValueError("Invalid Ollama address")
        connection = HTTPSConnection if url.scheme == "https" else HTTPConnection
        client = connection(url.hostname, url.port, timeout=timeout)
        try:
            client.request(
                "POST" if body is not None else "GET",
                url.path.rstrip("/") + path,
                body=json.dumps(body, ensure_ascii=False).encode()
                if body is not None
                else None,
                headers={"Content-Type": "application/json"},
            )
            response = client.getresponse()
            if response.status == 404:
                raise HTTPException(
                    503, "Модель ещё не установлена. Проверьте загрузку в Ollama."
                )
            if response.status != 200:
                raise HTTPException(
                    503,
                    "Ollama не смогла выполнить запрос. Проверьте модель и доступную память.",
                )
            raw = response.read(_MAX_RESPONSE_BYTES + 1)
        finally:
            client.close()
    except TimeoutError as error:
        raise HTTPException(
            504,
            "Ollama не успела ответить. Попробуйте ещё раз или выберите подбор по правилам.",
        ) from error
    except (OSError, HTTPError, ValueError) as error:
        raise HTTPException(
            503, "Нет связи с Ollama. Попробуйте позже или выберите подбор по правилам."
        ) from error
    if len(raw) > _MAX_RESPONSE_BYTES:
        raise invalid_response()
    try:
        result = json.loads(raw)
    except (ValueError, RecursionError) as error:
        raise invalid_response() from error
    if not isinstance(result, dict):
        raise invalid_response()
    return result


def model_status() -> ModelStatus:
    model = model_name()
    try:
        models = _request("/api/tags", timeout=2).get("models")
    except HTTPException:
        models = None
    if not isinstance(models, list):
        return ModelStatus(model=model, status="offline")
    names = {model, f"{model}:latest"}
    ready = any(
        isinstance(item, dict)
        and isinstance(item.get("name"), str)
        and item["name"] in names
        for item in models
    )
    return ModelStatus(model=model, status="ready" if ready else "missing")


def chat(
    model: str, system: str, data: dict[str, Any], schema: dict[str, Any]
) -> dict[str, Any]:
    if not _INFERENCE_SLOTS.acquire(blocking=False):
        raise HTTPException(429, "Модель сейчас занята. Повторите подбор чуть позже.")
    try:
        response = _request(
            "/api/chat",
            timeout=_timeout(),
            body={
                "model": model,
                "stream": False,
                "think": False,
                "format": schema,
                "options": {"temperature": 0, "num_ctx": 8192, "num_predict": 1024},
                "messages": [
                    {"role": "system", "content": system},
                    {
                        "role": "user",
                        "content": json.dumps(
                            data, ensure_ascii=False, separators=(",", ":")
                        ),
                    },
                ],
            },
        )
    finally:
        _INFERENCE_SLOTS.release()
    message = response.get("message")
    if (
        response.get("done") is not True
        or response.get("done_reason") == "length"
        or not isinstance(message, dict)
        or not isinstance(message.get("content"), str)
    ):
        raise invalid_response()
    try:
        result = json.loads(message["content"])
    except (ValueError, RecursionError) as error:
        raise invalid_response() from error
    if not isinstance(result, dict):
        raise invalid_response()
    return result
