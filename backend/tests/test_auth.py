"""Registre, login, 401 indistingible, refresh, logout, rol per defecte."""

USER = {"username": "alice", "password": "alice-pass-123"}

def register(client, body=USER, token=None):
    """POST /auth/register, opcionalment amb un token d'accés."""
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    return client.post("/auth/register", json=body, headers=headers)

def login(client, creds=USER):
    """POST /auth/login."""
    return client.post("/auth/login", json=creds)

def test_register_defaults_to_user_role(client):
    """El registre retorna 201, rol user i mai el hash de la contrasenya."""
    response = register(client)
    assert response.status_code == 201
    assert response.json()["role"] == "user"
    assert "password" not in response.text

def test_register_duplicate_username(client):
    """Un nom d'usuari repetit dona 409 CONFLICT."""
    register(client)
    response = register(client)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "CONFLICT"

def test_register_invalid_data(client):
    """Una contrasenya massa curta dona 400 amb el camp a details."""
    response = register(client, {"username": "bob", "password": "x"})
    assert response.status_code == 400
    assert response.json()["error"]["details"][0]["field"] == "password"

def test_only_admin_can_create_admin(client, admin):
    """Sense token o amb un usuari normal no es pot crear un admin; amb un admin sí."""
    new_admin = {"username": "boss", "password": "boss-pass-123", "role": "admin"}
    assert register(client, new_admin).status_code == 403
    register(client)
    user_token = login(client).json()["access_token"]
    assert register(client, new_admin, user_token).status_code == 403
    admin_token = login(client, admin).json()["access_token"]
    response = register(client, new_admin, admin_token)
    assert response.status_code == 201
    assert response.json()["role"] == "admin"

def test_login_returns_tokens(client):
    """El login retorna els dos tokens, la caducitat i el rol."""
    register(client)
    body = login(client).json()
    assert body["access_token"] and body["refresh_token"]
    assert body["expires_in"] > 0
    assert body["role"] == "user"

def test_login_errors_are_indistinguishable(client):
    """Usuari inexistent i contrasenya incorrecta donen exactament el mateix 401."""
    register(client)
    wrong_password = login(client, {"username": "alice", "password": "wrong-pass"})
    unknown_user = login(client, {"username": "nobody", "password": "wrong-pass"})
    assert wrong_password.status_code == unknown_user.status_code == 401
    # Tot igual excepte el request_id, que és diferent a cada petició
    a, b = wrong_password.json()["error"], unknown_user.json()["error"]
    assert {**a, "request_id": None} == {**b, "request_id": None}

def test_refresh_returns_new_access_token(client):
    """Un token de refresc vàlid es canvia per un token d'accés nou."""
    register(client)
    refresh_token = login(client).json()["refresh_token"]
    response = client.post("/auth/refresh", json={"refresh_token": refresh_token})
    assert response.status_code == 200
    assert response.json()["access_token"]

def test_logout_revokes_refresh_token(client):
    """Després del logout, el token de refresc ja no serveix (ni per tornar a fer logout)."""
    register(client)
    refresh_token = login(client).json()["refresh_token"]
    assert client.post("/auth/logout", json={"refresh_token": refresh_token}).status_code == 204
    assert client.post("/auth/refresh", json={"refresh_token": refresh_token}).status_code == 401
    assert client.post("/auth/logout", json={"refresh_token": refresh_token}).status_code == 401
