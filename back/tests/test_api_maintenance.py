from datetime import date, timedelta

from tests.helpers import API, auth_headers, create_car, days_ago

TODAY = date.today()


async def _rule_payload(**overrides):
    payload = {
        "title": "Замена масла в двигателе",
        "description": "Моторное масло и масляный фильтр",
        "interval_km": 5000,
        "interval_months": 6,
        "baseline_date": days_ago(170).isoformat(),
        "baseline_odometer_km": 10_000,
        "is_active": True,
    }
    payload.update(overrides)
    return payload


async def _schedule(client, headers, car_id):
    response = await client.get(
        f"{API}/cars/{car_id}/maintenance/schedule", headers=headers
    )
    assert response.status_code == 200, response.text
    return response.json()


async def _create_record(client, headers, car_id, **overrides):
    payload = {
        "reading_date": TODAY.isoformat(),
        "odometer_km": 10_200,
        "title": "Замена масла в двигателе",
        "works": "Масло 5W-30, масляный фильтр",
        **overrides,
    }
    return await client.post(
        f"{API}/cars/{car_id}/maintenance/records", headers=headers, json=payload
    )


async def test_rule_validation_and_crud(client):
    headers = await auth_headers(client)
    car = await create_car(
        client, headers, initial_odometer_km=10_000, initial_odometer_date=days_ago(200)
    )
    car_id = car["id"]

    no_intervals = await client.post(
        f"{API}/cars/{car_id}/maintenance/rules",
        headers=headers,
        json=await _rule_payload(interval_km=None, interval_months=None),
    )
    assert no_intervals.status_code == 422

    above_current = await client.post(
        f"{API}/cars/{car_id}/maintenance/rules",
        headers=headers,
        json=await _rule_payload(baseline_odometer_km=10_001),
    )
    assert above_current.status_code == 422
    assert above_current.json()["error"]["code"] == "baseline_above_current"

    future_baseline = await client.post(
        f"{API}/cars/{car_id}/maintenance/rules",
        headers=headers,
        json=await _rule_payload(baseline_date=(TODAY + timedelta(days=1)).isoformat()),
    )
    assert future_baseline.status_code == 422

    created = await client.post(
        f"{API}/cars/{car_id}/maintenance/rules",
        headers=headers,
        json=await _rule_payload(),
    )
    assert created.status_code == 201, created.text
    rule = created.json()
    assert rule["title"] == "Замена масла в двигателе"
    assert rule["interval_km"] == 5000
    assert rule["baseline_odometer_km"] == 10_000

    listed = (
        await client.get(f"{API}/cars/{car_id}/maintenance/rules", headers=headers)
    ).json()
    assert [r["id"] for r in listed] == [rule["id"]]

    cleared_both = await client.patch(
        f"{API}/maintenance/rules/{rule['id']}",
        headers=headers,
        json={"interval_km": None, "interval_months": None},
    )
    assert cleared_both.status_code == 422
    assert cleared_both.json()["error"]["code"] == "rule_no_intervals"

    updated = await client.patch(
        f"{API}/maintenance/rules/{rule['id']}",
        headers=headers,
        json={"interval_km": None, "title": "Замена масла (только по времени)"},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["interval_km"] is None
    assert updated.json()["interval_months"] == 6

    stranger = await auth_headers(client, "stranger@example.com")
    assert (
        await client.get(f"{API}/cars/{car_id}/maintenance/rules", headers=stranger)
    ).status_code == 404
    assert (
        await client.patch(
            f"{API}/maintenance/rules/{rule['id']}", headers=stranger, json={"title": "X"}
        )
    ).status_code == 404
    assert (
        await client.delete(f"{API}/maintenance/rules/{rule['id']}", headers=stranger)
    ).status_code == 404


async def test_schedule_soon_then_completion_resets_and_rule_lifecycle(client):
    headers = await auth_headers(client)
    car = await create_car(
        client, headers, initial_odometer_km=10_000, initial_odometer_date=days_ago(200)
    )
    car_id = car["id"]
    rule = (
        await client.post(
            f"{API}/cars/{car_id}/maintenance/rules",
            headers=headers,
            json=await _rule_payload(),
        )
    ).json()

    # Baseline ~170 days ago + 6 months => due in ~10-14 days: time trigger is SOON.
    schedule = await _schedule(client, headers, car_id)
    assert len(schedule) == 1
    item = schedule[0]
    assert item["rule_id"] == rule["id"]
    assert item["status"] == "soon"
    assert item["primary_trigger"] == "time"
    assert 1 <= item["time"]["remaining_days"] <= 30
    assert item["time"]["status"] == "soon"
    assert item["mileage"]["remaining_km"] == 5000
    assert item["mileage"]["status"] == "ok"
    assert item["effective_due_date"] == item["time"]["due_date"]

    # Complete the work linked to the rule: both limits reset.
    completed = await _create_record(
        client,
        headers,
        car_id,
        maintenance_rule_id=rule["id"],
        cost=5000,
        note="Сделано у официального дилера",
    )
    assert completed.status_code == 201, completed.text
    record = completed.json()
    assert record["maintenance_rule_id"] == rule["id"]
    assert record["rule_title"] == rule["title"]
    assert record["cost"] == 5000.0
    assert record["expense_id"] is not None
    assert record["reading_date"] == TODAY.isoformat()
    assert record["odometer_km"] == 10_200

    schedule = await _schedule(client, headers, car_id)
    item = schedule[0]
    assert item["status"] == "ok"
    assert item["anchor_date"] == TODAY.isoformat()
    assert item["anchor_odometer_km"] == 10_200
    assert item["current_odometer_km"] == 10_200
    assert item["mileage"]["due_km"] == 15_200
    assert item["mileage"]["remaining_km"] == 5000
    assert item["time"]["due_date"] == _add_months(TODAY, 6).isoformat()
    assert item["time"]["remaining_days"] > 30

    # A maintenance record automatically creates a linked expense.
    expenses = (await client.get(f"{API}/expenses", headers=headers)).json()
    maintenance_expenses = [e for e in expenses if e["category"] == "maintenance"]
    assert len(maintenance_expenses) == 1
    expense = maintenance_expenses[0]
    assert expense["amount"] == 5000.0
    assert expense["source_type"] == "maintenance"
    assert expense["source_id"] == record["id"]
    assert expense["note"] == "Замена масла в двигателе"
    assert expense["is_editable"] is False
    assert (
        await client.patch(
            f"{API}/expenses/{expense['id']}", headers=headers, json={"amount": 1}
        )
    ).status_code == 409

    # Editing the record syncs the expense amount and note.
    updated = await client.patch(
        f"{API}/maintenance/records/{record['id']}",
        headers=headers,
        json={"cost": 5500, "title": "Замена масла и фильтра", "odometer_km": 10_250},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["cost"] == 5500.0
    assert updated.json()["odometer_km"] == 10_250
    expenses = (await client.get(f"{API}/expenses", headers=headers)).json()
    assert expenses[0]["amount"] == 5500.0
    assert expenses[0]["note"] == "Замена масла и фильтра"

    # Odometer change via the maintenance record leaves an audit trail.
    odometer = (
        await client.get(f"{API}/cars/{car_id}/odometer", headers=headers)
    ).json()
    reading = next(r for r in odometer if r["id"] == record["odometer_reading_id"])
    assert reading["source"] == "maintenance"
    assert reading["value_km"] == 10_250
    assert reading["corrections"][0]["old_value_km"] == 10_200
    assert "записи ТО" in reading["corrections"][0]["reason"]
    item = (await _schedule(client, headers, car_id))[0]
    assert item["anchor_odometer_km"] == 10_250
    assert item["mileage"]["due_km"] == 15_250
    assert item["mileage"]["remaining_km"] == 5000

    # Cost can be removed (null) and added again.
    removed_cost = await client.patch(
        f"{API}/maintenance/records/{record['id']}",
        headers=headers,
        json={"cost": None},
    )
    assert removed_cost.status_code == 200
    assert removed_cost.json()["cost"] is None
    assert removed_cost.json()["expense_id"] is None
    assert (await client.get(f"{API}/expenses", headers=headers)).json() == []

    readded = await client.patch(
        f"{API}/maintenance/records/{record['id']}",
        headers=headers,
        json={"cost": 3000},
    )
    assert readded.status_code == 200
    assert readded.json()["cost"] == 3000.0
    assert len((await client.get(f"{API}/expenses", headers=headers)).json()) == 1

    # An ad-hoc record without a rule does not move the schedule anchor.
    ad_hoc = await _create_record(
        client,
        headers,
        car_id,
        reading_date=days_ago(1).isoformat(),
        odometer_km=10_200,
        title="Щётки стеклоочистителя",
        works="Замена щёток",
        maintenance_rule_id=None,
    )
    assert ad_hoc.status_code == 201, ad_hoc.text
    assert ad_hoc.json()["cost"] is None
    assert ad_hoc.json()["maintenance_rule_id"] is None
    item = (await _schedule(client, headers, car_id))[0]
    assert item["anchor_odometer_km"] == 10_250

    records = (
        await client.get(f"{API}/cars/{car_id}/maintenance/records", headers=headers)
    ).json()
    assert len(records) == 2

    # Deleting the linked completion reverts the schedule to the baseline.
    deleted = await client.delete(
        f"{API}/maintenance/records/{record['id']}", headers=headers
    )
    assert deleted.status_code == 204
    assert (await client.get(f"{API}/expenses", headers=headers)).json() == []
    item = (await _schedule(client, headers, car_id))[0]
    assert item["status"] == "soon"
    assert item["anchor_odometer_km"] == 10_000
    assert item["current_odometer_km"] == 10_200  # ad-hoc record is still a reading

    # Deactivate -> disappears from the schedule, rules list still contains it.
    off = await client.patch(
        f"{API}/maintenance/rules/{rule['id']}", headers=headers, json={"is_active": False}
    )
    assert off.status_code == 200
    assert await _schedule(client, headers, car_id) == []
    assert len(
        (await client.get(f"{API}/cars/{car_id}/maintenance/rules", headers=headers)).json()
    ) == 1
    await client.patch(
        f"{API}/maintenance/rules/{rule['id']}", headers=headers, json={"is_active": True}
    )

    # Completing once more and then deleting the rule keeps the record but unlinks it.
    second = await _create_record(
        client,
        headers,
        car_id,
        odometer_km=10_400,
        maintenance_rule_id=rule["id"],
        cost=2000,
    )
    assert second.status_code == 201, second.text
    second_record = second.json()
    assert (
        await client.delete(f"{API}/maintenance/rules/{rule['id']}", headers=headers)
    ).status_code == 204
    assert await _schedule(client, headers, car_id) == []
    records = (
        await client.get(f"{API}/cars/{car_id}/maintenance/records", headers=headers)
    ).json()
    kept = next(r for r in records if r["id"] == second_record["id"])
    assert kept["maintenance_rule_id"] is None
    assert kept["rule_title"] is None
    assert kept["cost"] == 2000.0
    # Deleting a rule does not delete its record's expense.
    expenses = (await client.get(f"{API}/expenses", headers=headers)).json()
    assert [e["source_id"] for e in expenses] == [second_record["id"]]


async def test_record_warning_confirmation_and_ownership(client):
    headers = await auth_headers(client)
    car = await create_car(
        client, headers, initial_odometer_km=10_000, initial_odometer_date=days_ago(30)
    )
    car_id = car["id"]

    suspicious = await _create_record(client, headers, car_id, odometer_km=30_000)
    assert suspicious.status_code == 409
    assert suspicious.json()["error"]["code"] == "odometer_confirmation_required"
    assert any(
        w["code"] == "large_jump"
        for w in suspicious.json()["error"]["details"]["warnings"]
    )
    confirmed = await _create_record(
        client,
        headers,
        car_id,
        odometer_km=30_000,
        acknowledge_warnings=True,
    )
    assert confirmed.status_code == 201, confirmed.text

    stranger = await auth_headers(client, "stranger@example.com")
    assert (
        await client.post(
            f"{API}/cars/{car_id}/maintenance/records",
            headers=stranger,
            json={
                "reading_date": TODAY.isoformat(),
                "odometer_km": 30_100,
                "title": "Тест",
                "works": "Тест",
            },
        )
    ).status_code == 404
    assert (
        await client.patch(
            f"{API}/maintenance/records/{confirmed.json()['id']}",
            headers=stranger,
            json={"title": "Взлом"},
        )
    ).status_code == 404
    assert (
        await client.delete(
            f"{API}/maintenance/records/{confirmed.json()['id']}", headers=stranger
        )
    ).status_code == 404

    # A rule from another car cannot be attached.
    other_car = await create_car(
        client, headers, initial_odometer_km=50_000, initial_odometer_date=days_ago(30)
    )
    other_rule = (
        await client.post(
            f"{API}/cars/{other_car['id']}/maintenance/rules",
            headers=headers,
            json=await _rule_payload(baseline_odometer_km=50_000),
        )
    ).json()
    mismatch = await _create_record(
        client,
        headers,
        car_id,
        odometer_km=30_200,
        acknowledge_warnings=True,
        maintenance_rule_id=other_rule["id"],
    )
    assert mismatch.status_code == 404


def _add_months(start: date, months: int) -> date:
    import calendar

    month_index = start.month - 1 + months
    year = start.year + month_index // 12
    month = month_index % 12 + 1
    day = min(start.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)
