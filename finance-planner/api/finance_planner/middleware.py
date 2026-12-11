from collections.abc import Callable
import contextvars
import logging
import re
import uuid

from django.http import HttpRequest, HttpResponse
from django.utils.cache import patch_cache_control

REQUEST_ID_HEADER = "X-Request-ID"
API_PATH_PREFIX = "/api/"
# Номер от прокси или клиента принимается, только если он короткий и без пробелов: перевод строки в нём подделал бы строку журнала
CLIENT_REQUEST_ID_PATTERN = re.compile(r"[A-Za-z0-9._-]{1,64}")

current_request_id: contextvars.ContextVar[str | None] = contextvars.ContextVar("current_request_id", default=None)


def choose_request_id(request: HttpRequest) -> str:
    client_request_id = request.headers.get(REQUEST_ID_HEADER, "")

    if CLIENT_REQUEST_ID_PATTERN.fullmatch(client_request_id) is not None:
        return client_request_id

    return str(uuid.uuid4())


def ensure_request_id(request: HttpRequest) -> str:
    # Без промежуточного слоя, например при прямом вызове обработчика ошибок в тесте, номер выдаётся здесь
    if not hasattr(request, "request_id"):
        request.request_id = str(uuid.uuid4())

    return request.request_id


class RequestIdMiddleware:
    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        request.request_id = choose_request_id(request)
        context_token = current_request_id.set(request.request_id)

        try:
            response = self.get_response(request)
        finally:
            current_request_id.reset(context_token)

        response[REQUEST_ID_HEADER] = request.request_id

        # Ответы API несут личные финансовые данные, поэтому ни браузер, ни промежуточный прокси не сохраняют их у себя
        if request.path.startswith(API_PATH_PREFIX):
            patch_cache_control(response, no_store=True)

        return response


class RequestIdFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        text = super().format(record)
        request_id = current_request_id.get()

        if request_id is None:
            return text

        # Запись, сделанная во время запроса, начинается с его номера: по номеру из ответа 500 трассировка находится в журнале
        return f"[{request_id}] {text}"
