from datetime import date, timedelta

from tests.helpers import API, auth_headers, car_payload, create_car, days_ago


async def test_car_crud_and_initial_odometer(client):
    headers = await auth_headers(client)

    created = await client.post(
        f"{API}/cars",
        headers=headers,
        json=car_payload(initial_odometer_km=12_345, initial_odometer_date=days_ago(30)),
    )
    assert created.status_code == 201, created.text
    car = created.json()
    assert car["make"] == "Toyota"
    assert car["plate_number"] == "А123ВС777"
    assert car["vin"] == "XW7BF4FK00S123456"
    assert car["engine_volume_l"] == 2.5
    assert car["current_odometer_km"] == 12_345
    assert car["current_odometer_date"] == days_ago(30).isoformat()
    assert car["history_started_at"] == days_ago(30).isoformat()

    odometer = (
        await client.get(f"{API}/cars/{car['id']}/odometer", headers=headers)
    ).json()
    assert len(odometer) == 1
    assert odometer[0]["source"] == "initial"
    assert odometer[0]["value_km"] == 12_345

    listing = await client.get(f"{API}/cars", headers=headers)
    assert listing.status_code == 200
    assert [c["id"] for c in listing.json()] == [car["id"]]

    patched = await client.patch(
        f"{API}/cars/{car['id']}",
        headers=headers,
        json={"nickname": "Семейный", "power_hp": 249, "color": None},
    )
    assert patched.status_code == 200
    assert patched.json()["nickname"] == "Семейный"
    assert patched.json()["power_hp"] == 249
    assert patched.json()["color"] is None

    deleted = await client.delete(f"{API}/cars/{car['id']}", headers=headers)
    assert deleted.status_code == 204
    assert (await client.get(f"{API}/cars/{car['id']}", headers=headers)).status_code == 404


async def test_car_validation(client):
    headers = await auth_headers(client)
    bad_vin = await client.post(
        f"{API}/cars", headers=headers, json=car_payload(vin="BADVIN")
    )
    assert bad_vin.status_code == 422
    bad_year = await client.post(
        f"{API}/cars", headers=headers, json=car_payload(year=1800)
    )
    assert bad_year.status_code == 422
    future = await client.post(
        f"{API}/cars",
        headers=headers,
        json=car_payload(initial_odometer_date=date.today() + timedelta(days=1)),
    )
    assert future.status_code == 422
    assert future.json()["error"]["code"] == "car_future_date"


async def test_cars_are_isolated_between_users(client):
    owner_headers = await auth_headers(client, "owner@example.com")
    car = await create_car(client, owner_headers)
    stranger_headers = await auth_headers(client, "stranger@example.com")

    assert (await client.get(f"{API}/cars", headers=stranger_headers)).json() == []
    for method, path, kwargs in [
        ("get", f"{API}/cars/{car['id']}", {}),
        ("patch", f"{API}/cars/{car['id']}", {"json": {"nickname": "Взлом"}}),
        ("delete", f"{API}/cars/{car['id']}", {}),
        ("get", f"{API}/cars/{car['id']}/odometer", {}),
        ("get", f"{API}/cars/{car['id']}/fuel", {}),
        ("get", f"{API}/cars/{car['id']}/maintenance/schedule", {}),
        ("get", f"{API}/cars/{car['id']}/maintenance/records", {}),
        ("get", f"{API}/cars/{car['id']}/maintenance/rules", {}),
    ]:
        response = await getattr(client, method)(path, headers=stranger_headers, **kwargs)
        assert response.status_code == 404, (method, path, response.text)


async def test_manual_odometer_validation_and_confirmation(client):
    headers = await auth_headers(client)
    car = await create_car(
        client, headers, initial_odometer_km=10_000, initial_odometer_date=days_ago(40)
    )
    car_id = car["id"]

    ok = await client.post(
        f"{API}/cars/{car_id}/odometer",
        headers=headers,
        json={"reading_date": days_ago(20).isoformat(), "value_km": 10_500, "note": "Поездка"},
    )
    assert ok.status_code == 201, ok.text
    reading = ok.json()
    assert reading["source"] == "manual"
    assert reading["linked_entry"] is None

    # Decreasing odometer is a hard error.
    lower = await client.post(
        f"{API}/cars/{car_id}/odometer",
        headers=headers,
        json={"reading_date": days_ago(10).isoformat(), "value_km": 10_400},
    )
    assert lower.status_code == 422
    assert lower.json()["error"]["code"] == "odometer_below_previous"
    assert lower.json()["error"]["details"]["previous_value_km"] == 10_500

    # Backdated reading above the following reading is rejected.
    over_next = await client.post(
        f"{API}/cars/{car_id}/odometer",
        headers=headers,
        json={"reading_date": days_ago(30).isoformat(), "value_km": 10_700},
    )
    assert over_next.status_code == 422
    assert over_next.json()["error"]["code"] == "odometer_above_next"

    # Before the history start and future dates are rejected.
    before_start = await client.post(
        f"{API}/cars/{car_id}/odometer",
        headers=headers,
        json={"reading_date": days_ago(41).isoformat(), "value_km": 9_000},
    )
    assert before_start.status_code == 422
    assert before_start.json()["error"]["code"] == "odometer_before_history_start"
    future = await client.post(
        f"{API}/cars/{car_id}/odometer",
        headers=headers,
        json={"reading_date": (date.today() + timedelta(days=1)).isoformat(), "value_km": 11_000},
    )
    assert future.status_code == 422

    # A large jump requires explicit confirmation.
    suspicious_payload = {
        "reading_date": days_ago(5).isoformat(),
        "value_km": 18_000,
    }
    suspicious = await client.post(
        f"{API}/cars/{car_id}/odometer", headers=headers, json=suspicious_payload
    )
    assert suspicious.status_code == 409
    assert suspicious.json()["error"]["code"] == "odometer_confirmation_required"
    assert suspicious.json()["error"]["details"]["warnings"][0]["code"] == "large_jump"

    confirmed = await client.post(
        f"{API}/cars/{car_id}/odometer",
        headers=headers,
        json={**suspicious_payload, "acknowledge_warnings": True},
    )
    assert confirmed.status_code == 201
    assert confirmed.json()["value_km"] == 18_000

    listed = (
        await client.get(f"{API}/cars/{car_id}/odometer", headers=headers)
    ).json()
    assert [r["value_km"] for r in listed] == [18_000, 10_500, 10_000]


async def test_corrections_audit_and_timeline_revalidation(client):
    headers = await auth_headers(client)
    car = await create_car(
        client, headers, initial_odometer_km=10_000, initial_odometer_date=days_ago(40)
    )
    car_id = car["id"]
    later = (
        await client.post(
            f"{API}/cars/{car_id}/odometer",
            headers=headers,
            json={"reading_date": days_ago(10).isoformat(), "value_km": 10_500},
        )
    ).json()
    earliest = (
        await client.get(f"{API}/cars/{car_id}/odometer", headers=headers)
    ).json()[-1]
    assert earliest["source"] == "initial"

    # Reason is mandatory.
    no_reason = await client.post(
        f"{API}/odometer/{later['id']}/corrections",
        headers=headers,
        json={"value_km": 10_400, "reason": " "},
    )
    assert no_reason.status_code == 422

    # Same value is rejected.
    same = await client.post(
        f"{API}/odometer/{later['id']}/corrections",
        headers=headers,
        json={"value_km": 10_500, "reason": "Опечатка"},
    )
    assert same.status_code == 422
    assert same.json()["error"]["code"] == "correction_no_change"

    # Correcting below the previous reading is rejected.
    too_low = await client.post(
        f"{API}/odometer/{later['id']}/corrections",
        headers=headers,
        json={"value_km": 9_900, "reason": "Опечатка"},
    )
    assert too_low.status_code == 422
    assert too_low.json()["error"]["code"] == "odometer_below_previous"

    corrected = await client.post(
        f"{API}/odometer/{later['id']}/corrections",
        headers=headers,
        json={"value_km": 10_400, "reason": "Опечатка в показании"},
    )
    assert corrected.status_code == 200, corrected.text
    body = corrected.json()
    assert body["value_km"] == 10_400
    assert len(body["corrections"]) == 1
    assert body["corrections"][0]["old_value_km"] == 10_500
    assert body["corrections"][0]["new_value_km"] == 10_400
    assert body["corrections"][0]["reason"] == "Опечатка в показании"

    # Initial reading can also be corrected (same date, still earliest).
    initial_fixed = await client.post(
        f"{API}/odometer/{earliest['id']}/corrections",
        headers=headers,
        json={"value_km": 9_900, "reason": "Уточнение"},
    )
    assert initial_fixed.status_code == 200, initial_fixed.text
    car_after = (await client.get(f"{API}/cars/{car_id}", headers=headers)).json()
    assert car_after["current_odometer_km"] == 10_400
    assert car_after["history_started_at"] == days_ago(40).isoformat()


async def test_delete_reading_rules(client):
    headers = await auth_headers(client)
    car = await create_car(
        client, headers, initial_odometer_km=10_000, initial_odometer_date=days_ago(20)
    )
    car_id = car["id"]
    initial = (
        await client.get(f"{API}/cars/{car_id}/odometer", headers=headers)
    ).json()[0]
    initial_delete = await client.delete(
        f"{API}/odometer/{initial['id']}", headers=headers
    )
    assert initial_delete.status_code == 409
    assert initial_delete.json()["error"]["code"] == "reading_not_removable"

    manual = (
        await client.post(
            f"{API}/cars/{car_id}/odometer",
            headers=headers,
            json={"reading_date": days_ago(5).isoformat(), "value_km": 10_200},
        )
    ).json()
    deleted = await client.delete(f"{API}/odometer/{manual['id']}", headers=headers)
    assert deleted.status_code == 204

    fuel = await client.post(
        f"{API}/cars/{car_id}/fuel",
        headers=headers,
        json={
            "reading_date": days_ago(3).isoformat(),
            "odometer_km": 10_300,
            "volume_l": 30,
            "total_cost": 1800,
            "is_full_tank": True,
        },
    )
    assert fuel.status_code == 201, fuel.text
    linked_delete = await client.delete(
        f"{API}/odometer/{fuel.json()['odometer_reading_id']}", headers=headers
    )
    assert linked_delete.status_code == 409
    assert linked_delete.json()["error"]["code"] == "reading_not_removable"
