from tests.helpers import API, DEFAULT_PASSWORD, register_user


async def test_register_returns_user_and_tokens(client):
    response = await client.post(
        f"{API}/auth/register",
        json={
            "email": "Owner@Example.COM",
            "password": DEFAULT_PASSWORD,
            "display_name": "  Алексей  ",
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["user"]["email"] == "owner@example.com"
    assert body["user"]["display_name"] == "Алексей"
    assert "password" not in body["user"]
    assert "password_hash" not in body["user"]
    assert response.cookies.get("refresh_token")


async def test_duplicate_email_rejected(client):
    await register_user(client)
    response = await client.post(
        f"{API}/auth/register",
        json={
            "email": "OWNER@example.com",
            "password": DEFAULT_PASSWORD,
            "display_name": "Другой",
        },
    )
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "email_taken"


async def test_login_me_and_invalid_credentials(client):
    await register_user(client)
    # New client session: clear auth cookie and use a fresh login.
    client.cookies.clear()

    bad = await client.post(
        f"{API}/auth/login",
        json={"email": "owner@example.com", "password": "wrong-password"},
    )
    assert bad.status_code == 401
    assert bad.json()["error"]["code"] == "invalid_credentials"

    unknown = await client.post(
        f"{API}/auth/login",
        json={"email": "nobody@example.com", "password": DEFAULT_PASSWORD},
    )
    assert unknown.status_code == 401
    assert unknown.json()["error"]["code"] == "invalid_credentials"

    good = await client.post(
        f"{API}/auth/login",
        json={"email": "OWNER@example.com", "password": DEFAULT_PASSWORD},
    )
    assert good.status_code == 200
    token = good.json()["access_token"]

    me = await client.get(
        f"{API}/auth/me", headers={"Authorization": f"Bearer {token}"}
    )
    assert me.status_code == 200
    assert me.json()["email"] == "owner@example.com"


async def test_refresh_rotates_cookie_and_logout_clears_session(client):
    await register_user(client)
    refreshed = await client.post(f"{API}/auth/refresh")
    assert refreshed.status_code == 200
    new_token = refreshed.json()["access_token"]
    assert refreshed.cookies.get("refresh_token")

    me = await client.get(
        f"{API}/auth/me", headers={"Authorization": f"Bearer {new_token}"}
    )
    assert me.status_code == 200

    logout = await client.post(f"{API}/auth/logout")
    assert logout.status_code == 200

    after_logout = await client.post(f"{API}/auth/refresh")
    assert after_logout.status_code == 401
    assert after_logout.json()["error"]["code"] == "refresh_invalid"


async def test_refresh_without_cookie_rejected(client):
    response = await client.post(f"{API}/auth/refresh")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "refresh_invalid"


async def test_protected_endpoints_require_token(client):
    for path in (f"{API}/cars", f"{API}/auth/me", f"{API}/dashboard", f"{API}/expenses"):
        response = await client.get(path)
        assert response.status_code == 401, path
        assert response.json()["error"]["code"] == "not_authenticated"

    invalid = await client.get(
        f"{API}/cars", headers={"Authorization": "Bearer not-a-jwt"}
    )
    assert invalid.status_code == 401


async def test_register_validation_errors(client):
    response = await client.post(
        f"{API}/auth/register",
        json={"email": "not-an-email", "password": "123", "display_name": ""},
    )
    assert response.status_code == 422
    body = response.json()["error"]
    assert body["code"] == "validation_error"
    fields = {item["field"] for item in body["details"]}
    assert {"email", "password", "display_name"} <= fields


async def test_access_token_cannot_be_used_as_refresh_token(client):
    data = await register_user(client)
    # Overwrite refresh cookie with the access token: /refresh must reject it.
    client.cookies.set("refresh_token", data["access_token"], path="/api/v1/auth")
    response = await client.post(f"{API}/auth/refresh")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "refresh_invalid"
