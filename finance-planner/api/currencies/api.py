from django.http import HttpRequest
from ninja import Router

from currencies.models import ExchangeRate
from currencies.schemas import ExchangeRateListOut
from users.schemas import CurrencyCode, PlannerDate

exchange_rates_router = Router(tags=["Курсы валют"])


@exchange_rates_router.get("", response={200: ExchangeRateListOut}, summary="Курсы валют на дату")
def list_exchange_rates(request: HttpRequest, date: PlannerDate | None = None, currency: CurrencyCode | None = None) -> dict[str, object]:
    # По одному курсу на валюту: на запрошенную дату или последний до неё. Без даты берётся «сегодня» пользователя,
    # поэтому курс на завтра, загруженный заранее, в список раньше срока не попадает
    rates_date = date if date is not None else request.user.get_today()
    rates = ExchangeRate.objects.latest_by_currency(rates_date)

    if currency is not None:
        rates = rates.filter(currency=currency)

    return {"items": rates}
