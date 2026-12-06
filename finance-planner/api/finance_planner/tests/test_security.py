from datetime import date
from decimal import Decimal
from http import HTTPStatus
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys

from django.core.exceptions import ImproperlyConfigured
from django.test import Client
import pytest
from pytest_django.fixtures import Settings

from finance_planner.settings import PLACEHOLDER_SECRET, read_integer
from finance_planner.testing import JsonSender
from finance_planner.tests.test_contract import build_sample_body, ContractRoute, describe_route, PATH_PARAMETER_PATTERN, PROTECTED_ROUTES
from ledger.models import Account, Category, Operation, RecurringRule, Transfer
from ledger.tests.factories import make_account, make_operation, make_transfer
from planning.models import Budget, Goal
from users.api import LOGIN_RATE, REGISTER_RATE
from users.models import User

# Пометка ASCII стоит в названиях и заметках чужих записей: кириллица в JSON приходит экранированной, а эта строка нет
FOREIGN_MARK = "FOREIGN-7f3a"
API_ROOT = Path(__file__).resolve().parents[2]
LOGIN_URL = "/api/auth/login"
REGISTER_URL = "/api/auth/register"
LOGIN_LIMIT = int(LOGIN_RATE.split("/")[0])
REGISTER_LIMIT = int(REGISTER_RATE.split("/")[0])
# Эти переменные могут ослаблять настройки в config/.env, а проверка --deploy должна видеть значения production по умолчанию
PRODUCTION_DEFAULT_VARIABLES = ("DJANGO_SECURE_HSTS_SECONDS", "DJANGO_SECURE_SSL_REDIRECT")
OBJECT_ROUTES = [route for route in PROTECTED_ROUTES if PATH_PARAMETER_PATTERN.search(route.path)]
LIST_ROUTES = [route for route in PROTECTED_ROUTES if route.method == "GET" and not PATH_PARAMETER_PATTERN.search(route.path)]

pytestmark = pytest.mark.django_db


@pytest.fixture
def foreign_ids(other_user: User) -> dict[str, int]:
    # У второго пользователя есть запись каждого вида: первый не должен ни увидеть, ни изменить, ни удалить ни одну из них
    account = make_account(other_user, name=f"Счёт {FOREIGN_MARK}")
    savings_account = make_account(other_user, name=f"Копилка {FOREIGN_MARK}", kind="savings")
    category = Category.objects.create(user=other_user, name=f"Категория {FOREIGN_MARK}", kind="expense")
    operation = make_operation(account, category, note=FOREIGN_MARK)
    transfer = make_transfer(account, savings_account, "10.00")
    Transfer.objects.filter(id=transfer.id).update(note=FOREIGN_MARK)
    budget = Budget.objects.create(user=other_user, category=category, month=date(2026, 11, 1), limit_amount=Decimal("100.00"))
    goal = Goal.objects.create(user=other_user, name=f"Цель {FOREIGN_MARK}", target_amount=Decimal("100.00"), deadline=date(2027, 1, 1))

    rule = RecurringRule.objects.create(
        user=other_user,
        name=f"Правило {FOREIGN_MARK}",
        account=account,
        category=category,
        amount=Decimal("100.00"),
        frequency="monthly",
        day=1,
        start_date=date(2026, 12, 1),
        next_date=date(2026, 12, 1),
    )

    return {
        "account_id": account.id,
        "category_id": category.id,
        "operation_id": operation.id,
        "transfer_id": transfer.id,
        "budget_id": budget.id,
        "goal_id": goal.id,
        "rule_id": rule.id,
    }


def build_foreign_path(route: ContractRoute, foreign_ids: dict[str, int]) -> str:
    def replace_parameter(match: re.Match[str]) -> str:
        parameter_name = match.group(0).strip("{}")

        return str(foreign_ids[parameter_name])

    return PATH_PARAMETER_PATTERN.sub(replace_parameter, route.path)


def snapshot_foreign_rows(owner: User) -> list[object]:
    models = (Account, Category, Operation, Transfer, Budget, Goal, RecurringRule)

    return [list(model.objects.filter(user=owner).order_by("id").values()) for model in models]


@pytest.mark.usefixtures("signed_in_user")
@pytest.mark.parametrize("route", OBJECT_ROUTES, ids=describe_route)
def test_foreign_object_is_not_found_and_stays_untouched(
    route: ContractRoute,
    send_json: JsonSender,
    other_user: User,
    foreign_ids: dict[str, int],
) -> None:
    rows_before = snapshot_foreign_rows(other_user)
    response = send_json(route.method, build_foreign_path(route, foreign_ids), build_sample_body(route))

    assert response.status_code == HTTPStatus.NOT_FOUND
    assert response.json()["code"] == "not_found"
    assert snapshot_foreign_rows(other_user) == rows_before


@pytest.mark.usefixtures("signed_in_user", "foreign_ids")
@pytest.mark.parametrize("route", LIST_ROUTES, ids=describe_route)
def test_lists_show_no_foreign_rows(route: ContractRoute, csrf_client: Client) -> None:
    response = csrf_client.get(route.path)

    assert response.status_code == HTTPStatus.OK
    assert FOREIGN_MARK not in response.content.decode()


def test_session_cookie_is_hidden_from_scripts(send_json: JsonSender, user: User, user_password: str) -> None:
    response = send_json("POST", LOGIN_URL, {"username": user.username, "password": user_password})
    session_cookie = response.cookies["sessionid"]
    csrf_cookie = response.cookies["csrftoken"]

    assert session_cookie["httponly"] is True
    assert session_cookie["samesite"] == "Lax"
    # Токен CSRF интерфейс читает из куки сам, поэтому она открыта скриптам, но с чужих сайтов POST её не отправит
    assert csrf_cookie["httponly"] == ""
    assert csrf_cookie["samesite"] == "Lax"


def test_login_attempts_are_limited_per_address(send_json: JsonSender, user: User) -> None:
    wrong_credentials = {"username": user.username, "password": "wrong-password"}
    responses = [send_json("POST", LOGIN_URL, wrong_credentials) for _ in range(LOGIN_LIMIT + 1)]
    last_response = responses[-1]

    assert [response.status_code for response in responses[:LOGIN_LIMIT]] == [HTTPStatus.UNAUTHORIZED] * LOGIN_LIMIT
    assert last_response.status_code == HTTPStatus.TOO_MANY_REQUESTS
    assert last_response.json()["code"] == "too_many_requests"
    assert int(last_response["Retry-After"]) > 0


def test_login_limit_keeps_other_addresses_apart(csrf_client: Client, send_json: JsonSender, user: User, user_password: str) -> None:
    wrong_credentials = {"username": user.username, "password": "wrong-password"}

    for _ in range(LOGIN_LIMIT):
        send_json("POST", LOGIN_URL, wrong_credentials)

    # Второй клиент приходит через тот же прокси, а прокси добавляет его адрес последним значением X-Forwarded-For
    other_client = Client(enforce_csrf_checks=True, headers={"X-Forwarded-For": "10.0.0.2"})
    other_client.get("/api/auth/csrf")
    csrf_token = other_client.cookies["csrftoken"].value
    credentials = {"username": user.username, "password": user_password}
    response = other_client.post(LOGIN_URL, credentials, content_type="application/json", headers={"X-CSRFToken": csrf_token})

    assert response.status_code == HTTPStatus.OK


def test_value_set_by_the_client_does_not_split_the_quota(csrf_client: Client, user: User) -> None:
    # Клиент может прислать свой X-Forwarded-For, но прокси дописывает настоящий адрес последним, и ключом берётся он
    csrf_client.get("/api/auth/csrf")
    csrf_token = csrf_client.cookies["csrftoken"].value
    wrong_credentials = {"username": user.username, "password": "wrong-password"}
    status_codes = []

    for attempt in range(LOGIN_LIMIT + 1):
        forwarded_for = f"192.0.2.{attempt}, 10.0.0.7"
        headers = {"X-CSRFToken": csrf_token, "X-Forwarded-For": forwarded_for}
        response = csrf_client.post(LOGIN_URL, wrong_credentials, content_type="application/json", headers=headers)
        status_codes.append(response.status_code)

    assert status_codes[-1] == HTTPStatus.TOO_MANY_REQUESTS


def test_registration_attempts_are_limited_per_address(send_json: JsonSender) -> None:
    # Считаются и неудачные попытки: иначе перебор с заведомо отклоняемыми данными шёл бы без предела
    short_password_bodies = [{"username": f"user{number}", "password": "short"} for number in range(REGISTER_LIMIT + 1)]
    responses = [send_json("POST", REGISTER_URL, body) for body in short_password_bodies]
    last_response = responses[-1]

    assert [response.status_code for response in responses[:REGISTER_LIMIT]] == [HTTPStatus.UNPROCESSABLE_CONTENT] * REGISTER_LIMIT
    assert last_response.status_code == HTTPStatus.TOO_MANY_REQUESTS
    assert int(last_response["Retry-After"]) > 0
    assert not User.objects.exists()


@pytest.mark.parametrize(("is_debug", "expected_status"), [(True, HTTPStatus.OK), (False, HTTPStatus.NOT_FOUND)], ids=["debug", "production"])
@pytest.mark.parametrize("path", ["/api/docs", "/api/openapi.json"])
def test_api_description_is_open_only_in_debug_mode(
    client: Client,
    settings: Settings,
    path: str,
    is_debug: bool,
    expected_status: HTTPStatus,
) -> None:
    settings.DEBUG = is_debug
    response = client.get(path)

    assert response.status_code == expected_status


def run_with_production_settings(arguments: list[str], extra_environment: dict[str, str]) -> subprocess.CompletedProcess[str]:
    # Настройки читаются при запуске, поэтому production проверяется отдельным процессом с DJANGO_DEBUG=false
    inherited_environment = {name: value for name, value in os.environ.items() if name not in PRODUCTION_DEFAULT_VARIABLES}
    # Секреты свои у каждого запуска: в config/.env разработки могут остаться заглушки из образца
    production_environment = {
        "DJANGO_DEBUG": "false",
        "DJANGO_SECRET_KEY": secrets.token_urlsafe(50),
        "POSTGRES_PASSWORD": secrets.token_urlsafe(16),
    }

    environment = inherited_environment | production_environment | extra_environment
    command = [sys.executable, "manage.py", *arguments]

    return subprocess.run(command, cwd=API_ROOT, env=environment, capture_output=True, text=True, check=False)


def test_production_settings_pass_the_deploy_check() -> None:
    result = run_with_production_settings(["check", "--deploy", "--fail-level", "WARNING"], {})

    assert result.returncode == 0, result.stderr
    assert "System check identified no issues" in result.stdout


def test_production_refuses_placeholder_secrets() -> None:
    result = run_with_production_settings(["check"], {"DJANGO_SECRET_KEY": PLACEHOLDER_SECRET})

    assert result.returncode != 0
    assert f"Замените {PLACEHOLDER_SECRET}" in result.stderr


def test_production_shares_throttle_counters_between_workers() -> None:
    # Воркеры Gunicorn делят одну квоту попыток только через общий кэш в базе
    script = "from django.conf import settings; print(settings.CACHES[\"default\"][\"BACKEND\"])"
    result = run_with_production_settings(["shell", "--command", script], {})

    assert "django.core.cache.backends.db.DatabaseCache" in result.stdout, result.stderr


def test_negative_hsts_period_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DJANGO_SECURE_HSTS_SECONDS", "-1")

    with pytest.raises(ImproperlyConfigured):
        read_integer("DJANGO_SECURE_HSTS_SECONDS", default=31536000, minimum=0)


@pytest.mark.usefixtures("signed_in_user")
@pytest.mark.parametrize(
    ("path", "body", "field_name"),
    [
        ("/api/accounts", {"name": "к" * 101, "kind": "card"}, "name"),
        ("/api/categories", {"name": "к" * 61, "kind": "expense"}, "name"),
        ("/api/goals", {"name": "к" * 101, "target_amount": "100.00", "deadline": "2027-01-01"}, "name"),
    ],
    ids=["account-name", "category-name", "goal-name"],
)
def test_text_longer_than_its_column_is_rejected(send_json: JsonSender, path: str, body: dict[str, object], field_name: str) -> None:
    response = send_json("POST", path, body)
    errors = [(error["loc"][-1], error["type"]) for error in response.json()["detail"]]

    assert response.status_code == HTTPStatus.UNPROCESSABLE_CONTENT
    assert errors == [(field_name, "string_too_long")]
