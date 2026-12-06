from datetime import datetime, UTC
import zoneinfo

from django.core.management import call_command
import pytest
from pytest_django import Settings

from users.models import find_earliest_today, find_latest_today, User

# Самые далёкие от UTC пояса базы IANA: остров Бейкер отстаёт на 12 часов, острова Лайн опережают на 14
WESTERNMOST_TIME_ZONE = zoneinfo.ZoneInfo("Etc/GMT+12")
EASTERNMOST_TIME_ZONE = zoneinfo.ZoneInfo("Pacific/Kiritimati")

pytestmark = pytest.mark.django_db


def test_new_user_gets_server_time_zone(settings: Settings) -> None:
    settings.TIME_ZONE = "Europe/Samara"
    user = User.objects.create_user("boris", password="lantern-orbit-58")

    assert user.time_zone == "Europe/Samara"


def test_superuser_is_created_without_email() -> None:
    call_command("createsuperuser", interactive=False, username="admin", verbosity=0)
    admin_user = User.objects.get(username="admin")

    assert admin_user.is_superuser
    assert admin_user.email == ""


@pytest.mark.parametrize(
    "now",
    [
        datetime(2026, 12, 4, 9, 59, tzinfo=UTC),
        datetime(2026, 12, 4, 10, 0, tzinfo=UTC),
        datetime(2026, 12, 4, 12, 0, tzinfo=UTC),
        datetime(2026, 12, 4, 23, 30, tzinfo=zoneinfo.ZoneInfo("Asia/Yekaterinburg")),
    ],
    ids=["before-10-utc", "at-10-utc", "noon-utc", "yekaterinburg-evening"],
)
def test_today_range_matches_the_extreme_time_zones(now: datetime) -> None:
    # Самое раннее и самое позднее «сегодня» совпадают с датами в крайних поясах, в каком бы поясе ни был задан момент
    assert find_earliest_today(now) == now.astimezone(WESTERNMOST_TIME_ZONE).date()
    assert find_latest_today(now) == now.astimezone(EASTERNMOST_TIME_ZONE).date()
