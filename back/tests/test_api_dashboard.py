from datetime import date, timedelta

from tests.helpers import API, auth_headers, create_car, days_ago

TODAY = date.today()
PERIOD_FROM = days_ago(29)
PERIOD_TO = TODAY


async def _fuel(client, headers, car_id, *, day, km, volume, cost, full=True):
    response = await client.post(
        f"{API}/cars/{car_id}/fuel",
        headers=headers,
        json={
            "reading_date": days_ago(day).isoformat(),
            "odometer_km": km,
            "volume_l": volume,
            "total_cost": cost,
            "is_full_tank": full,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def _expense(client, headers, car_id, *, day, category, amount, note=None):
    response = await client.post(
        f"{API}/expenses",
        headers=headers,
        json={
            "car_id": car_id,
            "expense_date": days_ago(day).isoformat(),
            "category": category,
            "amount": amount,
            "note": note,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


async def _record(client, headers, car_id, *, day, km, title, works, cost=None, **extra):
    payload = {
        "reading_date": days_ago(day).isoformat(),
        "odometer_km": km,
        "title": title,
        "works": works,
        "cost": cost,
        **extra,
    }
    response = await client.post(
        f"{API}/cars/{car_id}/maintenance/records", headers=headers, json=payload
    )
    assert response.status_code == 201, response.text
    return response.json()


async def _seed_history(client, headers):
    car = await create_car(
        client, headers, initial_odometer_km=10_000, initial_odometer_date=days_ago(60)
    )
    car_id = car["id"]
    await _fuel(client, headers, car_id, day=58, km=10_200, volume=30, cost=1800)
    await _fuel(client, headers, car_id, day=40, km=10_500, volume=25, cost=1500)
    await _expense(client, headers, car_id, day=35, category="wash", amount=500, note="Мойка")
    await _fuel(client, headers, car_id, day=20, km=11_000, volume=30, cost=1800)
    await _expense(client, headers, car_id, day=15, category="repair", amount=3000, note="Колодки")
    await _fuel(
        client, headers, car_id, day=10, km=11_200, volume=10, cost=620, full=False
    )
    await _record(
        client,
        headers,
        car_id,
        day=8,
        km=11_300,
        title="Плановое ТО",
        works="Замена свечей",
        cost=2000,
    )
    await _fuel(client, headers, car_id, day=5, km=11_500, volume=25, cost=1550)
    await _expense(client, headers, car_id, day=3, category="insurance", amount=7000, note="КАСКО")

    rule = await client.post(
        f"{API}/cars/{car_id}/maintenance/rules",
        headers=headers,
        json={
            "title": "Замена ремня ГРМ",
            "interval_km": 1000,
            "baseline_date": days_ago(20).isoformat(),
            "baseline_odometer_km": 10_500,
        },
    )
    assert rule.status_code == 201, rule.text
    return car_id


async def test_dashboard_period_totals_metrics_and_upcoming(client):
    headers = await auth_headers(client)
    car_id = await _seed_history(client, headers)

    params = {
        "car_id": car_id,
        "from_date": PERIOD_FROM.isoformat(),
        "to_date": PERIOD_TO.isoformat(),
    }
    response = await client.get(f"{API}/dashboard", headers=headers, params=params)
    assert response.status_code == 200, response.text
    data = response.json()

    assert data["period"] == {
        "from_date": PERIOD_FROM.isoformat(),
        "to_date": PERIOD_TO.isoformat(),
        "days": 30,
    }

    # Expenses: current period 15 970; previous period includes the opening
    # fill-up (1 800), the second fill-up (1 500) and the wash (500) = 3 800.
    assert data["totals"]["total"] == 15970.0
    assert data["totals"]["previous_total"] == 3800.0
    assert data["totals"]["delta_percent"] == 320.3

    by_category = {c["category"]: c for c in data["by_category"]}
    assert by_category["insurance"]["amount"] == 7000.0
    assert by_category["fuel"]["amount"] == 3970.0
    assert by_category["repair"]["amount"] == 3000.0
    assert by_category["maintenance"]["amount"] == 2000.0
    assert len(by_category) == 4
    assert by_category["insurance"]["share_percent"] == 43.8
    assert sum(c["share_percent"] for c in data["by_category"]) == 100.0

    # A series covers every month of the period and sums to the same total.
    assert data["monthly"]
    assert round(sum(m["total"] for m in data["monthly"]), 2) == 15970.0
    assert round(sum(m["fuel"] for m in data["monthly"]), 2) == 3970.0
    assert round(sum(m["maintenance"] for m in data["monthly"]), 2) == 2000.0
    assert round(sum(m["repair"] for m in data["monthly"]), 2) == 3000.0
    assert round(sum(m["other"] for m in data["monthly"]), 2) == 7000.0

    metrics = data["metrics"]
    assert metrics["distance_km"] == 1000  # 10 500 (before period) -> 11 500
    assert metrics["previous_distance_km"] == 500  # 10 000 -> 10 500
    assert metrics["cost_per_km"] == 15.97  # 15 970 / 1 000
    assert metrics["cost_per_day"] == 532.33  # 15 970 / 30
    assert metrics["fuel_liters"] == 65.0
    assert metrics["fillup_count"] == 3
    assert metrics["maintenance_count"] == 1
    # Closed segments in the period: 30 l / 500 km = 6.0, 35 l / 500 km = 7.0
    assert metrics["average_consumption_l_per_100km"] == 6.5
    assert metrics["latest_consumption_l_per_100km"] == 7.0

    # Rule: due at 11 500 = current odometer -> DUE, mileage trigger.
    assert len(data["upcoming"]) == 1
    item = data["upcoming"][0]
    assert item["rule_id"] is not None
    assert item["status"] == "due"
    assert item["primary_trigger"] == "mileage"
    assert item["mileage"]["remaining_km"] == 0
    assert item["time"] is None
    assert item["current_odometer_km"] == 11_500


async def test_dashboard_all_cars_and_all_time(client):
    headers = await auth_headers(client)
    car1 = await _seed_history(client, headers)
    car2 = await create_car(
        client, headers, initial_odometer_km=50_000, initial_odometer_date=days_ago(20)
    )
    await _expense(client, headers, car2["id"], day=4, category="other", amount=1000, note="Эвакуатор")

    current = await client.get(
        f"{API}/dashboard",
        headers=headers,
        params={
            "from_date": PERIOD_FROM.isoformat(),
            "to_date": PERIOD_TO.isoformat(),
        },
    )
    assert current.status_code == 200, current.text
    data = current.json()
    assert data["totals"]["total"] == 16970.0
    assert data["totals"]["previous_total"] == 3800.0
    categories = {c["category"]: c["amount"] for c in data["by_category"]}
    assert categories["other"] == 1000.0
    assert data["metrics"]["distance_km"] == 1000  # second car has no movement yet
    # Per-car filter still works for the second car.
    only_car2 = (
        await client.get(f"{API}/dashboard", headers=headers, params={"car_id": car2["id"]})
    ).json()
    assert only_car2["totals"]["total"] == 1000.0
    assert only_car2["metrics"]["distance_km"] == 0
    assert only_car2["metrics"]["cost_per_km"] is None
    assert only_car2["upcoming"] == []

    # No dates => all time.
    all_time = await client.get(f"{API}/dashboard", headers=headers)
    assert all_time.status_code == 200, all_time.text
    data = all_time.json()
    assert data["period"]["from_date"] == days_ago(60).isoformat()
    assert data["period"]["to_date"] == TODAY.isoformat()
    assert data["period"]["days"] == 61
    assert data["totals"]["total"] == 20770.0
    assert data["totals"]["previous_total"] is None
    assert data["totals"]["delta_percent"] is None
    assert data["metrics"]["previous_distance_km"] is None
    assert data["metrics"]["distance_km"] == 1500  # 10 000 -> 11 500
    assert data["metrics"]["cost_per_km"] == 13.85  # 20 770 / 1 500
    # All segments: 25/300, 30/500, 35/500 => 90 l / 1 300 km = 6.92
    assert data["metrics"]["average_consumption_l_per_100km"] == 6.92
    assert data["metrics"]["latest_consumption_l_per_100km"] == 7.0
    assert round(sum(m["total"] for m in data["monthly"]), 2) == 20770.0
    assert len(data["upcoming"]) == 1


async def test_dashboard_validation_and_isolation(client):
    headers = await auth_headers(client)
    car_id = await _seed_history(client, headers)

    invalid = await client.get(
        f"{API}/dashboard",
        headers=headers,
        params={"from_date": TODAY.isoformat(), "to_date": days_ago(5).isoformat()},
    )
    assert invalid.status_code == 422
    assert invalid.json()["error"]["code"] == "invalid_date_range"

    stranger = await auth_headers(client, "stranger@example.com")
    hidden = await client.get(
        f"{API}/dashboard", headers=stranger, params={"car_id": car_id}
    )
    assert hidden.status_code == 404
    empty = (await client.get(f"{API}/dashboard", headers=stranger)).json()
    assert empty["totals"]["total"] == 0.0
    assert empty["by_category"] == []
    assert empty["metrics"]["distance_km"] == 0
    assert empty["upcoming"] == []


async def test_dashboard_period_without_expenses_but_with_future_metrics(client):
    headers = await auth_headers(client)
    car = await create_car(
        client, headers, initial_odometer_km=10_000, initial_odometer_date=days_ago(10)
    )
    car_id = car["id"]
    await client.post(
        f"{API}/cars/{car_id}/odometer",
        headers=headers,
        json={"reading_date": days_ago(2).isoformat(), "value_km": 10_400},
    )
    # A period before any history: zero metrics, no division by zero.
    early = await client.get(
        f"{API}/dashboard",
        headers=headers,
        params={
            "car_id": car_id,
            "from_date": days_ago(40).isoformat(),
            "to_date": days_ago(31).isoformat(),
        },
    )
    assert early.status_code == 200
    data = early.json()
    assert data["totals"]["total"] == 0.0
    assert data["metrics"]["distance_km"] == 0
    assert data["metrics"]["cost_per_km"] is None
    assert data["metrics"]["cost_per_day"] == 0.0
    assert data["monthly"]
    # A period covering only readings (no expenses) counts mileage.
    readings_only = await client.get(
        f"{API}/dashboard",
        headers=headers,
        params={
            "car_id": car_id,
            "from_date": days_ago(10).isoformat(),
            "to_date": TODAY.isoformat(),
        },
    )
    data = readings_only.json()
    assert data["totals"]["total"] == 0.0
    assert data["metrics"]["distance_km"] == 400
    assert data["metrics"]["cost_per_km"] == 0.0
    assert data["metrics"]["cost_per_day"] == 0.0
