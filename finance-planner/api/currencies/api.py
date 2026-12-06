from django.http import HttpRequest
from ninja import Router

from currencies.models import ExchangeRate
from currencies.schemas import ExchangeRateListOut
from users.schemas import CurrencyCode, PlannerDate

exchange_rates_router = Router(tags=["Курсы валют"])


@exchange_rates_router.get("", response={200: ExchangeRateListOut}, summary="Курсы валют на дату")
def list_exchange_rates(request: HttpRequest, date: PlannerDate | None = None, currency: CurrencyCode | None = None) -> dict[str, object]:
    # По одному курсу на валюту: на запрошенную дату или последний до неё, без даты последний загруженный
    rates = ExchangeRate.objects.latest_by_currency(date)

    if currency is not None:
        rates = rates.filter(currency=currency)

    return {"items": rates}
