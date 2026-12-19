from datetime import date, timedelta
from typing import Any

import httpx

API = "/api/v1"
DEFAULT_PASSWORD = "strongpass123"


async def register_user(
    client: httpx.AsyncClient,
    email: str = "owner@example.com",
    password: str = DEFAULT_PASSWORD,
    display_name: str = "Алексей",
) -> dict[str, Any]:
    response = await client.post(
        f"{API}/auth/register",
        json={"email": email, "password": password, "display_name": display_name},
    )
    assert response.status_code == 201, response.text
    return response.json()


async def auth_headers(
    client: httpx.AsyncClient,
    email: str = "owner@example.com",
    password: str = DEFAULT_PASSWORD,
) -> dict[str, str]:
    data = await register_user(client, email=email, password=password)
    return {"Authorization": f"Bearer {data['access_token']}"}


def car_payload(
    *,
    initial_odometer_km: int = 10_000,
    initial_odometer_date: date | None = None,
    **overrides: Any,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "make": "Toyota",
        "model": "Camry",
        "year": 2021,
        "vin": "XW7BF4FK00S123456",
        "plate_number": "а123вс777",
        "nickname": "Камри",
        "body_type": "Седан",
        "fuel_type": "АИ-95",
        "transmission": "Автомат",
        "engine_volume_l": 2.5,
        "power_hp": 200,
        "tank_capacity_l": 60,
        "color": "Белый",
        "initial_odometer_km": initial_odometer_km,
        "initial_odometer_date": (initial_odometer_date or date.today()).isoformat(),
    }
    payload.update(overrides)
    return payload


async def create_car(
    client: httpx.AsyncClient,
    headers: dict[str, str],
    *,
    initial_odometer_km: int = 10_000,
    initial_odometer_date: date | None = None,
    **overrides: Any,
) -> dict[str, Any]:
    response = await client.post(
        f"{API}/cars",
        headers=headers,
        json=car_payload(
            initial_odometer_km=initial_odometer_km,
            initial_odometer_date=initial_odometer_date,
            **overrides,
        ),
    )
    assert response.status_code == 201, response.text
    return response.json()


def days_ago(days: int) -> date:
    return date.today() - timedelta(days=days)
