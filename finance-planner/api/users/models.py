from datetime import date, datetime, timedelta, UTC
import functools
import zoneinfo

from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone

TIME_ZONE_MAX_LENGTH = 64
UNKNOWN_TIME_ZONE_MESSAGE = "Неизвестный часовой пояс"
# localtime в образе Python ссылается на пояс самого контейнера, а Factory в базе IANA значит «пояс не задан»
EXCLUDED_TIME_ZONE_NAMES = frozenset({"localtime", "Factory"})
# Самый западный часовой пояс отстаёт от UTC на 12 часов, самый восточный опережает на 14. Между датами в этих двух поясах
# лежит «сегодня» любого пользователя: так планировщик выбирает правила и дни курсов, не перебирая пояса
EARLIEST_UTC_OFFSET = timedelta(hours=-12)
LATEST_UTC_OFFSET = timedelta(hours=14)


@functools.cache
def get_known_time_zones() -> frozenset[str]:
    return frozenset(zoneinfo.available_timezones() - EXCLUDED_TIME_ZONE_NAMES)


def is_known_time_zone(name: str) -> bool:
    return name in get_known_time_zones()


def validate_time_zone(name: str) -> None:
    if not is_known_time_zone(name):
        raise ValidationError(UNKNOWN_TIME_ZONE_MESSAGE, code="unknown_time_zone")


def get_server_time_zone() -> str:
    return settings.TIME_ZONE


def find_earliest_today(now: datetime) -> date:
    utc_now = now.astimezone(UTC)

    return (utc_now + EARLIEST_UTC_OFFSET).date()


def find_latest_today(now: datetime) -> date:
    utc_now = now.astimezone(UTC)

    return (utc_now + LATEST_UTC_OFFSET).date()


class User(AbstractUser):
    # Почта при регистрации не собирается, поэтому createsuperuser её не спрашивает
    REQUIRED_FIELDS = []

    # Функция вместо значения: иначе пояс сервера попал бы в миграцию и зависел от DJANGO_TIME_ZONE при её создании.
    # Валидатор нужен админке: пояс в обход API должен проходить ту же проверку
    time_zone = models.CharField("часовой пояс", max_length=TIME_ZONE_MAX_LENGTH, default=get_server_time_zone, validators=[validate_time_zone])

    def get_today(self) -> date:
        # «Сегодня» у каждого пользователя своё: даты операций сверяются с его часовым поясом, а не с поясом сервера
        user_time_zone = zoneinfo.ZoneInfo(self.time_zone)

        return timezone.localdate(timezone=user_time_zone)
