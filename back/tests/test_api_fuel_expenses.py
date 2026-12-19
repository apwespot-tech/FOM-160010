from tests.helpers import API, auth_headers, create_car, days_ago


async def _add_fuel(client, headers, car_id, *, day, km, volume, cost, full=True, **extra):
    payload = {
        "reading_date": days_ago(day).isoformat(),
        "odometer_km": km,
        "volume_l": volume,
        "total_cost": cost,
        "is_full_tank": full,
        **extra,
    }
    response = await client.post(f"{API}/cars/{car_id}/fuel", headers=headers, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


async def test_fuel_history_consumption_and_linked_expenses(client):
    headers = await auth_headers(client)
    car = await create_car(
        client, headers, initial_odometer_km=10_000, initial_odometer_date=days_ago(40)
    )
    car_id = car["id"]

    f1 = await _add_fuel(
        client, headers, car_id, day=35, km=10_000, volume=40, cost=2400, station="Лукойл"
    )
    f2 = await _add_fuel(
        client, headers, car_id, day=25, km=10_300, volume=15, cost=900,
        full=False, station="Газпромнефть",
    )
    f3 = await _add_fuel(
        client, headers, car_id, day=15, km=10_500, volume=25, cost=1500, fuel_type="АИ-95"
    )
    f4 = await _add_fuel(
        client, headers, car_id, day=5, km=11_000, volume=35, cost=2100
    )

    assert f1["reading_date"] == days_ago(35).isoformat()
    assert f1["odometer_km"] == 10_000
    assert f1["price_per_l"] == 60.0
    assert f2["is_full_tank"] is False

    # Fuel history is newest first.
    history = (await client.get(f"{API}/cars/{car_id}/fuel", headers=headers)).json()
    assert [item["id"] for item in history] == [f4["id"], f3["id"], f2["id"], f1["id"]]

    # Consumption: segment 1 = 40 l / 500 km = 8.0; segment 2 = 35 l / 500 km = 7.0.
    consumption = (
        await client.get(f"{API}/cars/{car_id}/fuel/consumption", headers=headers)
    ).json()
    assert consumption["average_l_per_100km"] == 7.5
    assert consumption["latest_l_per_100km"] == 7.0
    assert consumption["average_cost_per_km"] == 4.5
    assert consumption["segment_count"] == 2
    assert consumption["reason"] is None
    assert len(consumption["assumptions"]) >= 5
    segment = consumption["segments"][0]
    assert segment["start_fuel_id"] == f1["id"]
    assert segment["end_fuel_id"] == f3["id"]
    assert segment["distance_km"] == 500
    assert segment["volume_l"] == 40.0
    assert segment["l_per_100km"] == 8.0
    assert consumption["segments"][1]["l_per_100km"] == 7.0

    # Every fill-up automatically creates exactly one fuel expense.
    expenses = (await client.get(f"{API}/expenses", headers=headers)).json()
    assert len(expenses) == 4
    assert {e["category"] for e in expenses} == {"fuel"}
    assert {e["source_type"] for e in expenses} == {"fuel"}
    assert all(e["is_editable"] is False for e in expenses)
    assert round(sum(e["amount"] for e in expenses), 2) == 6900.0
    f2_expense = next(e for e in expenses if e["source_id"] == f2["id"])
    assert f2_expense["note"] == "Газпромнефть"

    # Derived expenses cannot be edited/deleted from the expenses module.
    patch_expense = await client.patch(
        f"{API}/expenses/{f2_expense['id']}", headers=headers, json={"amount": 1}
    )
    assert patch_expense.status_code == 409
    assert patch_expense.json()["error"]["code"] == "expense_derived"
    delete_expense = await client.delete(
        f"{API}/expenses/{f2_expense['id']}", headers=headers
    )
    assert delete_expense.status_code == 409

    # Fuel/maintenance cannot be created manually as generic expenses.
    for category in ("fuel", "maintenance"):
        forbidden = await client.post(
            f"{API}/expenses",
            headers=headers,
            json={
                "car_id": car_id,
                "expense_date": days_ago(1).isoformat(),
                "category": category,
                "amount": 100,
            },
        )
        assert forbidden.status_code == 422
        assert forbidden.json()["error"]["code"] == "manual_category_forbidden"

    # Manual expense CRUD.
    insurance = await client.post(
        f"{API}/expenses",
        headers=headers,
        json={
            "car_id": car_id,
            "expense_date": days_ago(2).isoformat(),
            "category": "insurance",
            "amount": 5000,
            "note": "ОСАГО",
        },
    )
    assert insurance.status_code == 201, insurance.text
    insurance_id = insurance.json()["id"]
    assert insurance.json()["source_type"] == "manual"
    assert insurance.json()["is_editable"] is True
    patched = await client.patch(
        f"{API}/expenses/{insurance_id}", headers=headers, json={"amount": 5500}
    )
    assert patched.status_code == 200
    assert patched.json()["amount"] == 5500.0

    only_insurance = (
        await client.get(f"{API}/expenses", headers=headers, params={"category": "insurance"})
    ).json()
    assert [e["id"] for e in only_insurance] == [insurance_id]
    future = await client.post(
        f"{API}/expenses",
        headers=headers,
        json={"car_id": car_id, "expense_date": "2999-01-01", "category": "other", "amount": 10},
    )
    assert future.status_code == 422

    # Edit partial fill-up: volume/cost changes update consumption and the expense.
    updated = await client.patch(
        f"{API}/fuel/{f2['id']}",
        headers=headers,
        json={"volume_l": 20, "total_cost": 1200},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["volume_l"] == 20.0
    after_volume = (
        await client.get(f"{API}/cars/{car_id}/fuel/consumption", headers=headers)
    ).json()
    # Segment 1 volume 20 + 25 = 45 => 9.0 l/100km; segment 2 = 7.0; avg = 8.0.
    assert after_volume["segments"][0]["volume_l"] == 45.0
    assert after_volume["segments"][0]["l_per_100km"] == 9.0
    assert after_volume["average_l_per_100km"] == 8.0
    expenses_after = (await client.get(f"{API}/expenses", headers=headers)).json()
    assert next(e for e in expenses_after if e["source_id"] == f2["id"])["amount"] == 1200.0

    # Changing odometer of a linked reading revalidates and leaves an audit entry.
    invalid_move = await client.patch(
        f"{API}/fuel/{f2['id']}", headers=headers, json={"odometer_km": 9_000}
    )
    assert invalid_move.status_code == 422
    assert invalid_move.json()["error"]["code"] == "odometer_below_previous"
    moved = await client.patch(
        f"{API}/fuel/{f2['id']}", headers=headers, json={"odometer_km": 10_250}
    )
    assert moved.status_code == 200, moved.text
    odometer = (
        await client.get(f"{API}/cars/{car_id}/odometer", headers=headers)
    ).json()
    f2_reading = next(r for r in odometer if r["id"] == f2["odometer_reading_id"])
    assert f2_reading["value_km"] == 10_250
    assert f2_reading["linked_entry"]["kind"] == "fuel"
    assert f2_reading["corrections"][0]["reason"] == "Корректировка при редактировании заправки"

    # Consumption is unaffected by the partial fill-up odometer; the segment
    # distance is measured between full-tank endpoints.
    unchanged = (
        await client.get(f"{API}/cars/{car_id}/fuel/consumption", headers=headers)
    ).json()
    assert unchanged["average_l_per_100km"] == 8.0

    # Deleting the partial fill-up removes its expense and recalculates:
    # segment 1 = 25 l / 500 km = 5.0, segment 2 = 7.0, average = 6.0.
    deleted = await client.delete(f"{API}/fuel/{f2['id']}", headers=headers)
    assert deleted.status_code == 204
    final_consumption = (
        await client.get(f"{API}/cars/{car_id}/fuel/consumption", headers=headers)
    ).json()
    assert final_consumption["segments"][0]["volume_l"] == 25.0
    assert final_consumption["segments"][0]["l_per_100km"] == 5.0
    assert final_consumption["average_l_per_100km"] == 6.0
    remaining_odometer = (
        await client.get(f"{API}/cars/{car_id}/odometer", headers=headers)
    ).json()
    assert all(r["id"] != f2["odometer_reading_id"] for r in remaining_odometer)
    final_expenses = (await client.get(f"{API}/expenses", headers=headers)).json()
    assert all(e["source_id"] != f2["id"] for e in final_expenses)
    assert len(final_expenses) == 4  # 3 fuel + insurance
    total = round(sum(e["amount"] for e in final_expenses), 2)
    assert total == 2400 + 1500 + 2100 + 5500


async def test_consumption_without_full_tank_and_cascade_delete(client):
    headers = await auth_headers(client)
    car = await create_car(
        client, headers, initial_odometer_km=20_000, initial_odometer_date=days_ago(30)
    )
    car_id = car["id"]
    await _add_fuel(client, headers, car_id, day=20, km=20_500, volume=40, cost=2400)
    await _add_fuel(
        client, headers, car_id, day=10, km=20_800, volume=10, cost=650, full=False
    )
    consumption = (
        await client.get(f"{API}/cars/{car_id}/fuel/consumption", headers=headers)
    ).json()
    assert consumption["average_l_per_100km"] is None
    assert consumption["segment_count"] == 0
    assert "две заправки" in consumption["reason"]
    assert len(consumption["assumptions"]) >= 5

    # Period filter: segments are assigned by closing fill-up date.
    await _add_fuel(client, headers, car_id, day=5, km=21_000, volume=30, cost=1800)
    consumption = (
        await client.get(
            f"{API}/cars/{car_id}/fuel/consumption",
            headers=headers,
            params={"from_date": days_ago(7).isoformat(), "to_date": days_ago(1).isoformat()},
        )
    ).json()
    # Opening full at t-20, closing full at t-5: 500 km, 10 + 30 = 40 l => 8.0
    assert consumption["segment_count"] == 1
    assert consumption["average_l_per_100km"] == 8.0

    invalid_range = await client.get(
        f"{API}/cars/{car_id}/fuel",
        headers=headers,
        params={"from_date": days_ago(1).isoformat(), "to_date": days_ago(5).isoformat()},
    )
    assert invalid_range.status_code == 422

    # Separate user cannot touch fuel or expenses.
    stranger = await auth_headers(client, "stranger@example.com")
    fuel_id = (await client.get(f"{API}/cars/{car_id}/fuel", headers=headers)).json()[0]["id"]
    assert (
        await client.patch(f"{API}/fuel/{fuel_id}", headers=stranger, json={"volume_l": 1})
    ).status_code == 404
    assert (await client.delete(f"{API}/fuel/{fuel_id}", headers=stranger)).status_code == 404
    assert (await client.get(f"{API}/expenses", headers=stranger)).json() == []

    # Deleting the car cascades fuel, expenses and odometer readings.
    assert (await client.delete(f"{API}/cars/{car_id}", headers=headers)).status_code == 204
    assert (await client.get(f"{API}/expenses", headers=headers)).json() == []
