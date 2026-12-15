"""Register, login, indistinguishable 401, refresh, logout, default role."""

USER = {"username": "alice", "password": "alice-pass-123"}

# POST /auth/register, optionally with an access token.
def register(client, body=USER, token=None):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    return client.post("/auth/register", json=body, headers=headers)

# POST /auth/login.
def login(client, creds=USER):
    return client.post("/auth/login", json=creds)

# Registering returns 201, role user and never the password hash.
def test_register_defaults_to_user_role(client):
    response = register(client)
    assert response.status_code == 201
    assert response.json()["role"] == "user"
    assert "password" not in response.text

# A repeated username gives 409 CONFLICT.
def test_register_duplicate_username(client):
    register(client)
    response = register(client)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "CONFLICT"

# A password that is too short gives 400 with the field in details.
def test_register_invalid_data(client):
    response = register(client, {"username": "bob", "password": "x"})
    assert response.status_code == 400
    assert response.json()["error"]["details"][0]["field"] == "password"

# Without a token or as a normal user you cannot create an admin; as an admin you can.
def test_only_admin_can_create_admin(client, admin):
    new_admin = {"username": "boss", "password": "boss-pass-123", "role": "admin"}
    assert register(client, new_admin).status_code == 403
    register(client)
    user_token = login(client).json()["access_token"]
    assert register(client, new_admin, user_token).status_code == 403
    admin_token = login(client, admin).json()["access_token"]
    response = register(client, new_admin, admin_token)
    assert response.status_code == 201
    assert response.json()["role"] == "admin"

# Login returns both tokens, the expiry and the role.
def test_login_returns_tokens(client):
    register(client)
    body = login(client).json()
    assert body["access_token"] and body["refresh_token"]
    assert body["expires_in"] > 0
    assert body["role"] == "user"

# An unknown user and a wrong password give exactly the same 401.
# Everything is equal except the request_id, which is different in each request.
def test_login_errors_are_indistinguishable(client):
    register(client)
    wrong_password = login(client, {"username": "alice", "password": "wrong-pass"})
    unknown_user = login(client, {"username": "nobody", "password": "wrong-pass"})
    assert wrong_password.status_code == unknown_user.status_code == 401
    a, b = wrong_password.json()["error"], unknown_user.json()["error"]
    assert {**a, "request_id": None} == {**b, "request_id": None}

# A valid refresh token is exchanged for a new access token.
def test_refresh_returns_new_access_token(client):
    register(client)
    refresh_token = login(client).json()["refresh_token"]
    response = client.post("/auth/refresh", json={"refresh_token": refresh_token})
    assert response.status_code == 200
    assert response.json()["access_token"]

# After logout, the refresh token no longer works (not even to log out again).
def test_logout_revokes_refresh_token(client):
    register(client)
    refresh_token = login(client).json()["refresh_token"]
    assert client.post("/auth/logout", json={"refresh_token": refresh_token}).status_code == 204
    assert client.post("/auth/refresh", json={"refresh_token": refresh_token}).status_code == 401
    assert client.post("/auth/logout", json={"refresh_token": refresh_token}).status_code == 401
