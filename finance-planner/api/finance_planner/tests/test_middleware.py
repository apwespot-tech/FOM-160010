from http import HTTPStatus
import logging
import uuid

from django.test import Client
import pytest

from finance_planner.middleware import current_request_id, REQUEST_ID_HEADER, RequestIdFormatter

HEALTH_URL = "/api/health"
ACCOUNTS_URL = "/api/accounts"
UNKNOWN_API_URL = "/api/unknown"
ADMIN_LOGIN_URL = "/admin/login/"


def is_generated_request_id(value: str) -> bool:
    return str(uuid.UUID(value)) == value


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("path", "expected_status"),
    [
        (HEALTH_URL, HTTPStatus.OK),
        (ACCOUNTS_URL, HTTPStatus.UNAUTHORIZED),
        (UNKNOWN_API_URL, HTTPStatus.NOT_FOUND),
    ],
    ids=["success", "api-error", "unknown-path"],
)
def test_api_response_has_request_id_and_no_store(client: Client, path: str, expected_status: HTTPStatus) -> None:
    response = client.get(path)

    assert response.status_code == expected_status
    assert is_generated_request_id(response[REQUEST_ID_HEADER])
    assert response["Cache-Control"] == "no-store"


@pytest.mark.django_db
def test_each_request_gets_its_own_id(client: Client) -> None:
    first_response = client.get(HEALTH_URL)
    second_response = client.get(HEALTH_URL)

    assert first_response[REQUEST_ID_HEADER] != second_response[REQUEST_ID_HEADER]


@pytest.mark.django_db
def test_page_outside_api_keeps_its_cache_policy(client: Client) -> None:
    response = client.get(ADMIN_LOGIN_URL)

    assert is_generated_request_id(response[REQUEST_ID_HEADER])
    assert "no-cache" in response["Cache-Control"]


@pytest.mark.django_db
def test_client_request_id_is_kept(client: Client) -> None:
    response = client.get(HEALTH_URL, headers={REQUEST_ID_HEADER: "proxy-42.a_b"})

    assert response[REQUEST_ID_HEADER] == "proxy-42.a_b"


@pytest.mark.django_db
@pytest.mark.parametrize(
    "client_request_id",
    ["with space", "a" * 65, "строка", "line\nbreak", ""],
    ids=["space", "too-long", "cyrillic", "line-break", "empty"],
)
def test_unsafe_client_request_id_is_replaced(client: Client, client_request_id: str) -> None:
    response = client.get(HEALTH_URL, headers={REQUEST_ID_HEADER: client_request_id})

    assert is_generated_request_id(response[REQUEST_ID_HEADER])


def build_log_record(message: str) -> logging.LogRecord:
    return logging.LogRecord("finance_planner.errors", logging.ERROR, __file__, 1, message, None, None)


def test_formatter_starts_request_record_with_its_id() -> None:
    context_token = current_request_id.set("c5d0e7a2-sample")

    try:
        text = RequestIdFormatter().format(build_log_record("Сбой"))
    finally:
        current_request_id.reset(context_token)

    assert text == "[c5d0e7a2-sample] Сбой"


def test_formatter_leaves_record_outside_request_as_is() -> None:
    text = RequestIdFormatter().format(build_log_record("Планировщик запущен"))

    assert text == "Планировщик запущен"
