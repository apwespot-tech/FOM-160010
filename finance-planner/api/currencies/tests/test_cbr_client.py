from datetime import date
from decimal import Decimal
from email.message import Message
import itertools
from unittest import mock
from urllib.error import URLError

import pytest

from currencies import cbr_client
from currencies.cbr_client import RateFormatError, RateSourceError
from currencies.tests.factories import FIXTURES, FRIDAY_RESPONSE, SATURDAY_RESPONSE, USD_HISTORY_RESPONSE

USD_ID = "R01235"
XML_HEAD = "<?xml version=\"1.0\" encoding=\"windows-1251\"?>"


def read_fixture(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


def build_daily_response(currency_elements: str, rates_date: str = "05.12.2026") -> bytes:
    text = f"{XML_HEAD}<ValCurs Date=\"{rates_date}\" name=\"Foreign Currency Market\">{currency_elements}</ValCurs>"

    return text.encode("windows-1251")


def build_currency_element(code: str = "USD", nominal: str = "1", value: str = "83,3782", currency_id: str = USD_ID) -> str:
    return f"<Valute ID=\"{currency_id}\"><CharCode>{code}</CharCode><Nominal>{nominal}</Nominal><Value>{value}</Value></Valute>"


def find_rate(rates: list[cbr_client.ParsedRate], currency: str) -> cbr_client.ParsedRate:
    return next(rate for rate in rates if rate.currency == currency)


def test_daily_rates_are_read_as_published() -> None:
    daily_rates = cbr_client.parse_daily_rates(read_fixture(SATURDAY_RESPONSE))
    usd_rate = find_rate(daily_rates.rates, "USD")

    assert daily_rates.date == date(2026, 12, 5)
    assert len(daily_rates.rates) == 54
    assert usd_rate == cbr_client.ParsedRate(currency="USD", date=date(2026, 12, 5), nominal=1, value=Decimal("83.3782"))
    assert daily_rates.currency_ids["USD"] == USD_ID


@pytest.mark.parametrize(
    ("currency", "expected_nominal", "expected_value"),
    [("JPY", 100, Decimal("51.8070")), ("VND", 10000, Decimal("32.4429")), ("IRR", 1000000, Decimal("42.2298"))],
)
def test_nominal_is_kept_with_the_rate(currency: str, expected_nominal: int, expected_value: Decimal) -> None:
    daily_rates = cbr_client.parse_daily_rates(read_fixture(SATURDAY_RESPONSE))
    rate = find_rate(daily_rates.rates, currency)

    assert (rate.nominal, rate.value) == (expected_nominal, expected_value)


def test_rate_history_is_read_by_dates() -> None:
    history = cbr_client.parse_rate_history(read_fixture(USD_HISTORY_RESPONSE), "USD", USD_ID)
    rate_dates = [rate.date for rate in history]

    assert len(history) == 69
    assert rate_dates[0] == date(2026, 9, 1)
    assert rate_dates[-1] == date(2026, 12, 5)
    assert history[-1].value == Decimal("83.3782")
    # Курсы устанавливаются на рабочие дни и на субботу, а на воскресенье и понедельник отдельного курса нет
    assert date(2026, 12, 6) not in rate_dates


def test_history_of_another_currency_is_rejected() -> None:
    with pytest.raises(RateFormatError):
        cbr_client.parse_rate_history(read_fixture(USD_HISTORY_RESPONSE), "EUR", "R01239")


USD_ELEMENT = build_currency_element()
VALID_DAILY_RESPONSE = build_daily_response(USD_ELEMENT)
# Внутренняя сущность разбор не ломает, поэтому отказ даёт именно проверка объявления DTD
DTD_DAILY_RESPONSE = VALID_DAILY_RESPONSE.replace(b"?><ValCurs", b"?><!DOCTYPE ValCurs [<!ENTITY rate \"83,3782\">]><ValCurs")

UNEXPECTED_DAILY_RESPONSES = {
    "not-xml-declaration": b"<html>Service unavailable</html>",
    "other-encoding": VALID_DAILY_RESPONSE.replace(b"windows-1251", b"utf-8"),
    "broken-xml": XML_HEAD.encode("ascii") + b"<ValCurs Date=",
    "other-root": VALID_DAILY_RESPONSE.replace(b"ValCurs", b"Rates"),
    "dtd-declaration": DTD_DAILY_RESPONSE,
    "no-rates": build_daily_response(""),
    "iso-date": build_daily_response(USD_ELEMENT, rates_date="2026-12-05"),
    "missing-day": build_daily_response(USD_ELEMENT, rates_date="31.02.2026"),
    "decimal-point": build_daily_response(build_currency_element(value="83.3782")),
    "two-decimals": build_daily_response(build_currency_element(value="83,37")),
    "zero-rate": build_daily_response(build_currency_element(value="0,0000")),
    "zero-nominal": build_daily_response(build_currency_element(nominal="0")),
    "lowercase-code": build_daily_response(build_currency_element(code="usd")),
    "empty-id": build_daily_response(build_currency_element(currency_id="")),
    "repeated-currency": build_daily_response(USD_ELEMENT + USD_ELEMENT),
    "missing-code": build_daily_response("<Valute ID=\"R01235\"><Nominal>1</Nominal><Value>83,3782</Value></Valute>"),
}

UNEXPECTED_RESPONSE_IDS = list(UNEXPECTED_DAILY_RESPONSES)
UNEXPECTED_RESPONSE_CONTENTS = list(UNEXPECTED_DAILY_RESPONSES.values())


@pytest.mark.parametrize("content", UNEXPECTED_RESPONSE_CONTENTS, ids=UNEXPECTED_RESPONSE_IDS)
def test_unexpected_daily_response_is_rejected(content: bytes) -> None:
    with pytest.raises(RateFormatError):
        cbr_client.parse_daily_rates(content)


def build_headers(content_type: str) -> Message:
    headers = Message()
    headers["Content-Type"] = content_type

    return headers


@pytest.mark.parametrize("content_type", ["text/html; charset=windows-1251", "application/xml; charset=utf-8", "application/xml"])
def test_unexpected_content_type_is_rejected(content_type: str) -> None:
    with pytest.raises(RateFormatError):
        cbr_client.check_content_type(build_headers(content_type))


def test_xml_in_windows_1251_is_accepted() -> None:
    cbr_client.check_content_type(build_headers("application/xml; charset=windows-1251"))


def build_response(content: bytes, content_type: str = "application/xml; charset=windows-1251") -> mock.MagicMock:
    response = mock.MagicMock()
    response.headers = build_headers(content_type)
    # Ответ читается кусками до пустого куска, как у настоящего сокета
    response.read.side_effect = [content, b""]
    response.__enter__.return_value = response

    return response


def test_daily_request_asks_for_the_date_in_bank_format() -> None:
    response = build_response(read_fixture(FRIDAY_RESPONSE))

    with mock.patch.object(cbr_client, "urlopen", return_value=response) as urlopen:
        daily_rates = cbr_client.fetch_daily_rates(date(2026, 12, 4))

    request = urlopen.call_args.args[0]

    assert request.full_url == "https://www.cbr.ru/scripts/XML_daily.asp?date_req=04/12/2026"
    assert request.get_header("User-agent") == cbr_client.USER_AGENT
    assert urlopen.call_args.kwargs == {"timeout": cbr_client.TIMEOUT_SECONDS}
    assert daily_rates.date == date(2026, 12, 4)


def test_history_request_names_the_currency_and_the_period() -> None:
    response = build_response(read_fixture(USD_HISTORY_RESPONSE))

    with mock.patch.object(cbr_client, "urlopen", return_value=response) as urlopen:
        cbr_client.fetch_rate_history("USD", USD_ID, date(2026, 9, 1), date(2026, 12, 6))

    request = urlopen.call_args.args[0]
    expected_url = "https://www.cbr.ru/scripts/XML_dynamic.asp?date_req1=01/09/2026&date_req2=06/12/2026&VAL_NM_RQ=R01235"

    assert request.full_url == expected_url


@pytest.mark.parametrize(
    "error",
    [URLError("Name or service not known"), TimeoutError("timed out"), ConnectionResetError("reset")],
    ids=["no-connection", "timeout", "reset"],
)
def test_unavailable_bank_is_a_source_error(error: Exception) -> None:
    with mock.patch.object(cbr_client, "urlopen", side_effect=error), pytest.raises(RateSourceError):
        cbr_client.fetch_daily_rates(date(2026, 12, 4))


def test_oversized_response_is_rejected() -> None:
    oversized_content = b" " * (cbr_client.MAX_RESPONSE_BYTES + 1)
    response = build_response(oversized_content)

    with mock.patch.object(cbr_client, "urlopen", return_value=response), pytest.raises(RateFormatError):
        cbr_client.fetch_daily_rates(date(2026, 12, 4))


def test_slow_response_is_cut_by_the_total_deadline() -> None:
    # Каждый кусок приходит в пределах тайм-аута сокета, но весь ответ не укладывается в общий срок
    response = build_response(b"")
    response.read.side_effect = itertools.repeat(b"<")
    clock = itertools.chain([0.0, 1.0], itertools.repeat(cbr_client.TOTAL_READ_SECONDS + 1.0))

    with (
        mock.patch.object(cbr_client, "urlopen", return_value=response),
        mock.patch.object(cbr_client.time, "monotonic", side_effect=lambda: next(clock)),
        pytest.raises(RateSourceError),
    ):
        cbr_client.fetch_daily_rates(date(2026, 12, 4))


def test_response_of_another_type_is_rejected_before_reading() -> None:
    response = build_response(b"<html></html>", content_type="text/html; charset=utf-8")

    with mock.patch.object(cbr_client, "urlopen", return_value=response), pytest.raises(RateFormatError):
        cbr_client.fetch_daily_rates(date(2026, 12, 4))

    response.read.assert_not_called()
