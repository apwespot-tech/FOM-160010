from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from email.message import Message
from http.client import HTTPException, HTTPResponse
import re
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import xml.etree.ElementTree as ElementTree

from currencies.models import CURRENCY_CODE_PATTERN

DAILY_RATES_URL = "https://www.cbr.ru/scripts/XML_daily.asp"
RATE_HISTORY_URL = "https://www.cbr.ru/scripts/XML_dynamic.asp"
TIMEOUT_SECONDS = 10
# Тайм-аут сокета ограничивает одно чтение, а не весь ответ: сервер, который отдаёт ответ по байту, держал бы загрузку часами,
# а с ней и прогон правил в том же цикле планировщика. Поэтому у чтения ответа есть общий срок
TOTAL_READ_SECONDS = 30
READ_CHUNK_BYTES = 64 * 1024
# Курсы на день весят около 10 КБ, история одной валюты за год около 30 КБ. Ответ больше двух мегабайт значит, что пришло не то
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
EXPECTED_CHARSET = "windows-1251"
XML_CONTENT_TYPES = frozenset({"application/xml", "text/xml"})
# Своё имя клиента вместо Python-urllib: защита сайтов от ботов чаще отказывает клиенту без имени
USER_AGENT = "finance-planner/1.0"
REQUEST_DATE_FORMAT = "%d/%m/%Y"

DECLARED_ENCODING_PATTERN = re.compile(rb"<\?xml[^>]*encoding=\"([^\"]+)\"")
# Ответы банка обходятся без DTD. Объявление сущностей позволило бы раздуть небольшой ответ при разборе до сотен мегабайт
DTD_MARKUP_PATTERN = re.compile(rb"<!(DOCTYPE|ENTITY)", re.IGNORECASE)
RESPONSE_DATE_PATTERN = re.compile(r"([0-9]{2})\.([0-9]{2})\.([0-9]{4})")
CURRENCY_CODE_FORMAT = re.compile(CURRENCY_CODE_PATTERN)
CURRENCY_ID_PATTERN = re.compile(r"R[0-9A-Z]{4,7}")
NOMINAL_PATTERN = re.compile(r"[1-9][0-9]{0,8}")
# Банк России пишет курс с десятичной запятой и четырьмя знаками после неё: 83,3782. Целая часть влезает в numeric(12,4)
RATE_VALUE_PATTERN = re.compile(r"([0-9]{1,8}),([0-9]{4})")


class RateSourceError(Exception):
    pass


class RateFormatError(Exception):
    pass


@dataclass(frozen=True)
class ParsedRate:
    currency: str
    date: date
    nominal: int
    value: Decimal


@dataclass(frozen=True)
class DailyRates:
    date: date
    rates: list[ParsedRate]
    # Внутренний код Банка России вроде R01235 нужен только для запроса истории одной валюты, поэтому в базе его нет
    currency_ids: dict[str, str]


def check_content_type(headers: Message) -> None:
    content_type = headers.get_content_type()
    charset = headers.get_content_charset()

    if content_type not in XML_CONTENT_TYPES or charset != EXPECTED_CHARSET:
        raise RateFormatError(f"Неожиданный тип ответа: «{content_type}», кодировка «{charset}»")


def read_response(response: HTTPResponse) -> bytes:
    deadline = time.monotonic() + TOTAL_READ_SECONDS
    chunks = []
    received_bytes = 0

    while True:
        if time.monotonic() > deadline:
            raise RateSourceError("Банк России отвечает слишком долго")

        chunk = response.read(READ_CHUNK_BYTES)

        if not chunk:
            break

        chunks.append(chunk)
        received_bytes += len(chunk)

        if received_bytes > MAX_RESPONSE_BYTES:
            raise RateFormatError("Ответ больше ожидаемого")

    return b"".join(chunks)


def download(url: str) -> bytes:
    request = Request(url, headers={"Accept": "application/xml", "User-Agent": USER_AGENT})

    # Сюда попадают отказ соединения, ошибка TLS, ответ HTTP с кодом ошибки и тайм-аут: все они наследуют OSError
    try:
        with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            check_content_type(response.headers)

            return read_response(response)
    except (OSError, HTTPException) as error:
        raise RateSourceError(f"Банк России не ответил: {error}") from error


def read_declared_encoding(content: bytes) -> str:
    declaration = DECLARED_ENCODING_PATTERN.match(content)

    if declaration is None:
        return ""

    encoding_name = declaration.group(1).decode("ascii", "replace")

    return encoding_name.lower()


def parse_xml(content: bytes) -> ElementTree.Element:
    # Кодировку объявляет сам документ, и разбор опирается на неё. Ответ в другой кодировке исказил бы названия и числа
    if read_declared_encoding(content) != EXPECTED_CHARSET:
        raise RateFormatError("Ответ объявляет не ту кодировку")

    if DTD_MARKUP_PATTERN.search(content) is not None:
        raise RateFormatError("Ответ содержит объявление DTD")

    try:
        root = ElementTree.fromstring(content)
    except ElementTree.ParseError as error:
        raise RateFormatError(f"Ответ не разбирается как XML: {error}") from error

    if root.tag != "ValCurs":
        raise RateFormatError(f"Неожиданный корневой элемент «{root.tag}»")

    return root


def read_child_text(element: ElementTree.Element, tag: str) -> str:
    child = element.find(tag)

    if child is None or child.text is None:
        raise RateFormatError(f"В ответе нет поля «{tag}»")

    return child.text


def parse_response_date(text: str | None) -> date:
    if text is None:
        raise RateFormatError("В ответе нет даты")

    match = RESPONSE_DATE_PATTERN.fullmatch(text)

    if match is None:
        raise RateFormatError(f"Неожиданная дата в ответе: «{text}»")

    day_text, month_text, year_text = match.groups()

    try:
        return date(int(year_text), int(month_text), int(day_text))
    except ValueError as error:
        raise RateFormatError(f"Несуществующая дата в ответе: «{text}»") from error


def parse_currency_code(text: str) -> str:
    if CURRENCY_CODE_FORMAT.fullmatch(text) is None:
        raise RateFormatError(f"Неожиданный код валюты: «{text}»")

    return text


def parse_currency_id(text: str | None) -> str:
    if text is None:
        raise RateFormatError("В ответе нет идентификатора валюты")

    if CURRENCY_ID_PATTERN.fullmatch(text) is None:
        raise RateFormatError(f"Неожиданный идентификатор валюты: «{text}»")

    return text


def parse_nominal(text: str) -> int:
    if NOMINAL_PATTERN.fullmatch(text) is None:
        raise RateFormatError(f"Неожиданный номинал: «{text}»")

    return int(text)


def parse_rate_value(text: str) -> Decimal:
    match = RATE_VALUE_PATTERN.fullmatch(text)

    if match is None:
        raise RateFormatError(f"Неожиданный курс: «{text}»")

    integer_digits, fraction_digits = match.groups()
    value = Decimal(f"{integer_digits}.{fraction_digits}")

    if value <= 0:
        raise RateFormatError(f"Курс не больше нуля: «{text}»")

    return value


def parse_daily_rates(content: bytes) -> DailyRates:
    root = parse_xml(content)
    rates_date = parse_response_date(root.get("Date"))
    rates = []
    currency_ids = {}

    for currency_element in root.findall("Valute"):
        currency = parse_currency_code(read_child_text(currency_element, "CharCode"))

        if currency in currency_ids:
            raise RateFormatError(f"Валюта «{currency}» повторяется в ответе")

        currency_ids[currency] = parse_currency_id(currency_element.get("ID"))
        nominal = parse_nominal(read_child_text(currency_element, "Nominal"))
        value = parse_rate_value(read_child_text(currency_element, "Value"))
        rates.append(ParsedRate(currency=currency, date=rates_date, nominal=nominal, value=value))

    if not rates:
        raise RateFormatError("В ответе нет ни одного курса")

    return DailyRates(date=rates_date, rates=rates, currency_ids=currency_ids)


def parse_rate_history(content: bytes, currency: str, currency_id: str) -> list[ParsedRate]:
    root = parse_xml(content)
    response_currency_id = root.get("ID")

    if response_currency_id != currency_id:
        raise RateFormatError(f"Ответ пришёл не по той валюте: «{response_currency_id}»")

    rates = []
    seen_dates = set()

    # История может быть пустой: в выбранном периоде Банк России курс этой валюты не устанавливал
    for record in root.findall("Record"):
        rate_date = parse_response_date(record.get("Date"))

        if rate_date in seen_dates:
            raise RateFormatError(f"Дата «{rate_date}» повторяется в истории «{currency}»")

        seen_dates.add(rate_date)
        nominal = parse_nominal(read_child_text(record, "Nominal"))
        value = parse_rate_value(read_child_text(record, "Value"))
        rates.append(ParsedRate(currency=currency, date=rate_date, nominal=nominal, value=value))

    return rates


def format_request_date(value: date) -> str:
    return value.strftime(REQUEST_DATE_FORMAT)


def fetch_daily_rates(on_date: date) -> DailyRates:
    # На выходной или будущий день Банк России отдаёт последние установленные курсы с их собственной датой
    query = urlencode({"date_req": format_request_date(on_date)}, safe="/")
    content = download(f"{DAILY_RATES_URL}?{query}")

    return parse_daily_rates(content)


def fetch_rate_history(currency: str, currency_id: str, date_from: date, date_to: date) -> list[ParsedRate]:
    query_parameters = {
        "date_req1": format_request_date(date_from),
        "date_req2": format_request_date(date_to),
        "VAL_NM_RQ": currency_id,
    }

    query = urlencode(query_parameters, safe="/")
    content = download(f"{RATE_HISTORY_URL}?{query}")

    return parse_rate_history(content, currency, currency_id)
