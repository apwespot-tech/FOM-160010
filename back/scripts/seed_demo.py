"""Seed a demo account with realistic data through the public HTTP API.

Usage (backend must be running):
    .\\.venv\\Scripts\\python.exe scripts/seed_demo.py

Environment overrides:
    API_URL       default http://127.0.0.1:8000/api/v1
    DEMO_EMAIL    default demo@example.com
    DEMO_PASSWORD default strongpass123

The script registers the demo user (or logs in if it already exists), removes
existing cars of this demo account and creates fresh demo history.
"""

from __future__ import annotations

import os
import sys
from datetime import date, timedelta
from typing import Any

import httpx

API_URL = os.environ.get("API_URL", "http://127.0.0.1:8000/api/v1").rstrip("/")
EMAIL = os.environ.get("DEMO_EMAIL", "demo@example.com")
PASSWORD = os.environ.get("DEMO_PASSWORD", "strongpass123")
DISPLAY_NAME = "Алексей Тестов"


def days_ago(days: int) -> str:
    return (date.today() - timedelta(days=days)).isoformat()


def check(response: httpx.Response, action: str) -> Any:
    if response.is_error:
        try:
            detail = response.json()
        except Exception:  # noqa: BLE001
            detail = response.text
        raise RuntimeError(f"{action}: HTTP {response.status_code} — {detail}")
    if response.status_code == 204:
        return None
    return response.json()


def authenticate(client: httpx.Client) -> dict[str, str]:
    register = client.post(
        "/auth/register",
        json={"email": EMAIL, "password": PASSWORD, "display_name": DISPLAY_NAME},
    )
    if register.status_code == 201:
        data = register.json()
    elif register.status_code == 409:
        login = client.post(
            "/auth/login", json={"email": EMAIL, "password": PASSWORD}
        )
        data = check(login, "Вход демо-пользователя")
    else:
        check(register, "Регистрация демо-пользователя")
        raise AssertionError("unreachable")
    return {"Authorization": f"Bearer {data['access_token']}"}


def create_car(client: httpx.Client, headers: dict[str, str], payload: dict[str, Any]) -> int:
    car = check(client.post("/cars", headers=headers, json=payload), "Создание автомобиля")
    return int(car["id"])


def add_fuel(
    client: httpx.Client,
    headers: dict[str, str],
    car_id: int,
    *,
    days: int,
    odo: int,
    volume: float,
    cost: float,
    full: bool = True,
    station: str = "Лукойл",
    fuel_type: str = "АИ-95",
    note: str | None = None,
) -> None:
    check(
        client.post(
            f"/cars/{car_id}/fuel",
            headers=headers,
            json={
                "reading_date": days_ago(days),
                "odometer_km": odo,
                "volume_l": volume,
                "total_cost": cost,
                "is_full_tank": full,
                "fuel_type": fuel_type,
                "station": station,
                "note": note,
            },
        ),
        "Добавление заправки",
    )


def add_expense(
    client: httpx.Client,
    headers: dict[str, str],
    car_id: int,
    *,
    days: int,
    category: str,
    amount: float,
    note: str,
) -> None:
    check(
        client.post(
            "/expenses",
            headers=headers,
            json={
                "car_id": car_id,
                "expense_date": days_ago(days),
                "category": category,
                "amount": amount,
                "note": note,
            },
        ),
        "Добавление расхода",
    )


def add_rule(
    client: httpx.Client,
    headers: dict[str, str],
    car_id: int,
    *,
    title: str,
    description: str,
    interval_km: int | None,
    interval_months: int | None,
    baseline_days_ago: int,
    baseline_odo: int,
) -> None:
    check(
        client.post(
            f"/cars/{car_id}/maintenance/rules",
            headers=headers,
            json={
                "title": title,
                "description": description,
                "interval_km": interval_km,
                "interval_months": interval_months,
                "baseline_date": days_ago(baseline_days_ago),
                "baseline_odometer_km": baseline_odo,
                "is_active": True,
            },
        ),
        "Создание регламента",
    )


def main() -> int:
    # Windows consoles may default to cp1251/cp866; never crash on ₽ or dashes.
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:  # noqa: BLE001
            pass

    try:
        client = httpx.Client(base_url=API_URL, timeout=20.0)
    except Exception as exc:  # noqa: BLE001
        print(f"Не удалось создать HTTP-клиент: {exc}")
        return 1

    with client:
        try:
            health = client.get("/health")
            health.raise_for_status()
        except Exception as exc:  # noqa: BLE001
            print(f"Backend недоступен по адресу {API_URL}: {exc}")
            print("Запустите uvicorn и повторите скрипт.")
            return 1

        headers = authenticate(client)

        # Reset only this demo account's cars; other users are untouched.
        existing = check(client.get("/cars", headers=headers), "Загрузка автомобилей")
        for car in existing:
            check(client.delete(f"/cars/{car['id']}", headers=headers), "Очистка старого демо-авто")

        # --- Camry ---------------------------------------------------------
        camry_id = create_car(
            client,
            headers,
            {
                "make": "Toyota",
                "model": "Camry",
                "year": 2021,
                "vin": "XW7BF4FK00S123456",
                "plate_number": "А123ВС777",
                "nickname": "Камри",
                "body_type": "Седан",
                "fuel_type": "АИ-95",
                "transmission": "Автомат",
                "engine_volume_l": 2.5,
                "power_hp": 200,
                "tank_capacity_l": 60,
                "color": "Белый",
                "initial_odometer_km": 9000,
                "initial_odometer_date": days_ago(400),
            },
        )

        add_fuel(
            client, headers, camry_id, days=58, odo=10200, volume=30, cost=1860,
            station="Лукойл", note="Полный бак перед поездкой",
        )
        check(
            client.post(
                f"/cars/{camry_id}/maintenance/records",
                headers=headers,
                json={
                    "reading_date": days_ago(45),
                    "odometer_km": 10350,
                    "title": "Замена свечей зажигания",
                    "works": "Комплект свечей NGK, проверка катушек и наконечников",
                    "maintenance_rule_id": None,
                    "cost": 4200,
                    "note": "Сделано в сервисе на ТТК",
                },
            ),
            "Добавление записи ТО",
        )
        add_fuel(
            client, headers, camry_id, days=40, odo=10500, volume=20, cost=1260,
            station="Газпромнефть",
        )
        add_fuel(
            client, headers, camry_id, days=25, odo=10550, volume=10, cost=630,
            full=False, station="Лукойл", note="Долил перед трассой",
        )
        add_expense(
            client, headers, camry_id, days=30, category="repair", amount=3500,
            note="Замена тормозных колодок",
        )
        add_expense(
            client, headers, camry_id, days=20, category="insurance", amount=7200,
            note="ОСАГО на год",
        )
        add_fuel(
            client, headers, camry_id, days=12, odo=11000, volume=35, cost=2240,
            station="Татнефть",
        )
        add_expense(
            client, headers, camry_id, days=8, category="wash", amount=600,
            note="Комплексная мойка и химчистка",
        )
        add_fuel(
            client, headers, camry_id, days=2, odo=11450, volume=32, cost=2080,
            station="Лукойл",
        )

        add_rule(
            client, headers, camry_id,
            title="Замена масла в двигателе",
            description="Моторное масло 5W-30 и масляный фильтр",
            interval_km=10000, interval_months=6,
            baseline_days_ago=170, baseline_odo=10100,
        )
        add_rule(
            client, headers, camry_id,
            title="Проверка тормозной системы",
            description="Осмотр колодок, дисков и тормозной жидкости",
            interval_km=15000, interval_months=12,
            baseline_days_ago=380, baseline_odo=10000,
        )

        # --- Solaris (second car, OK schedule) -----------------------------
        solaris_id = create_car(
            client,
            headers,
            {
                "make": "Hyundai",
                "model": "Solaris",
                "year": 2019,
                "vin": "Z94K241BBKR123456",
                "plate_number": "В456ЕК777",
                "nickname": "Солярис",
                "body_type": "Седан",
                "fuel_type": "АИ-92",
                "transmission": "Автомат",
                "engine_volume_l": 1.6,
                "power_hp": 123,
                "tank_capacity_l": 50,
                "color": "Серый",
                "initial_odometer_km": 54000,
                "initial_odometer_date": days_ago(45),
            },
        )
        add_fuel(
            client, headers, solaris_id, days=25, odo=54400, volume=28, cost=1736,
            station="Роснефть", fuel_type="АИ-92",
        )
        add_expense(
            client, headers, solaris_id, days=10, category="insurance", amount=6800,
            note="ОСАГО",
        )
        add_expense(
            client, headers, solaris_id, days=6, category="wash", amount=550,
            note="Мойка кузова",
        )
        add_fuel(
            client, headers, solaris_id, days=5, odo=54850, volume=30, cost=1860,
            station="Роснефть", fuel_type="АИ-92",
        )
        add_rule(
            client, headers, solaris_id,
            title="Замена масла в двигателе",
            description="Масло 5W-30 и масляный фильтр",
            interval_km=10000, interval_months=12,
            baseline_days_ago=200, baseline_odo=52000,
        )

        dashboard = check(
            client.get("/dashboard", headers=headers),
            "Проверка сводки",
        )
        schedule = check(
            client.get(f"/cars/{camry_id}/maintenance/schedule", headers=headers),
            "Проверка регламентов",
        )

    print("Демо-данные созданы.")
    print(f"  Аккаунт: {EMAIL} / {PASSWORD}")
    print("  Автомобили: Камри (Toyota Camry), Солярис (Hyundai Solaris)")
    print("  Заправки: 7, записи ТО: 1, ручные расходы: 5, регламенты: 3")
    print(f"  Расходы за всё время: {dashboard['totals']['total']} руб.")
    print("  Ближайшие работы (Камри): " + ", ".join(
        f"{item['title']} — {item['status']}" for item in schedule
    ))
    return 0


if __name__ == "__main__":
    sys.exit(main())
