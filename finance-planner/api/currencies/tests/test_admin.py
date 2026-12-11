from http import HTTPStatus

from django.test import Client
import pytest

from currencies.models import ExchangeRate
from currencies.tests.factories import make_rate, SATURDAY

pytestmark = pytest.mark.django_db

RATES_ADMIN_URL = "/admin/currencies/exchangerate/"


def test_admin_lists_rates(admin_client: Client) -> None:
    make_rate("USD", SATURDAY, "83.3782")
    response = admin_client.get(RATES_ADMIN_URL)

    assert response.status_code == HTTPStatus.OK
    assert "USD" in response.content.decode()


def test_admin_cannot_add_rates(admin_client: Client) -> None:
    response = admin_client.get(f"{RATES_ADMIN_URL}add/")

    assert response.status_code == HTTPStatus.FORBIDDEN


def test_admin_shows_rate_read_only(admin_client: Client) -> None:
    rate = make_rate("USD", SATURDAY, "83.3782")
    change_url = f"{RATES_ADMIN_URL}{rate.id}/change/"
    response = admin_client.post(change_url, {"currency": "USD", "date": "2026-12-05", "nominal": "1", "value": "1.0000"})
    rate.refresh_from_db()

    assert response.status_code == HTTPStatus.FORBIDDEN
    assert str(rate.value) == "83.3782"


def test_admin_cannot_delete_rates(admin_client: Client) -> None:
    rate = make_rate("USD", SATURDAY, "83.3782")
    response = admin_client.post(f"{RATES_ADMIN_URL}{rate.id}/delete/", {"post": "yes"})

    assert response.status_code == HTTPStatus.FORBIDDEN
    assert ExchangeRate.objects.filter(id=rate.id).exists()
