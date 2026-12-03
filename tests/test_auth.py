from tests.conftest import register


def test_register_devuelve_token_y_usuario(client):
    res = client.post("/api/auth/register", json={
        "username": "valen", "email": "valen@example.com", "password": "secreto123"})
    assert res.status_code == 201
    body = res.json()
    assert body["token_type"] == "bearer"
    assert body["user"]["username"] == "valen"
    assert "password" not in body["user"] and "password_hash" not in body["user"]


def test_email_duplicado_es_rechazado(client):
    register(client, "valen")
    res = client.post("/api/auth/register", json={
        "username": "otro", "email": "valen@example.com", "password": "secreto123"})
    assert res.status_code == 400


def test_contrasena_muy_corta_o_muy_larga_es_rechazada(client):
    for password in ("123", "x" * 73):
        res = client.post("/api/auth/register", json={
            "username": "valen", "email": "valen@example.com", "password": password})
        assert res.status_code == 422


def test_login_correcto_e_incorrecto(client):
    register(client, "valen")
    ok = client.post("/api/auth/login", json={
        "email": "valen@example.com", "password": "secreto123"})
    assert ok.status_code == 200 and ok.json()["access_token"]

    mal = client.post("/api/auth/login", json={
        "email": "valen@example.com", "password": "incorrecta"})
    assert mal.status_code == 401


def test_me_requiere_token(client):
    assert client.get("/api/auth/me").status_code in (401, 403)
    headers = register(client, "valen")
    res = client.get("/api/auth/me", headers=headers)
    assert res.status_code == 200 and res.json()["username"] == "valen"


def test_token_invalido_es_rechazado(client):
    res = client.get("/api/auth/me", headers={"Authorization": "Bearer token-falso"})
    assert res.status_code == 401


def test_email_duplicado_sin_distinguir_mayusculas(client):
    register(client, "valen")
    res = client.post("/api/auth/register", json={
        "username": "otro", "email": "Valen@Example.COM", "password": "secreto123"})
    assert res.status_code == 400


def test_username_duplicado_sin_distinguir_mayusculas(client):
    register(client, "valen")
    res = client.post("/api/auth/register", json={
        "username": "VALEN", "email": "otro@example.com", "password": "secreto123"})
    assert res.status_code == 400


def test_username_con_arroba_o_espacios_es_rechazado(client):
    for username in ("a@b.com", "con espacio"):
        res = client.post("/api/auth/register", json={
            "username": username, "email": "x@example.com", "password": "secreto123"})
        assert res.status_code == 422


def test_login_con_username(client):
    register(client, "valen")
    for identifier in ("valen", "VALEN", " valen "):
        res = client.post("/api/auth/login", json={
            "identifier": identifier, "password": "secreto123"})
        assert res.status_code == 200, identifier
        assert res.json()["user"]["username"] == "valen"


def test_login_con_email_en_cualquier_capitalizacion(client):
    register(client, "valen")
    res = client.post("/api/auth/login", json={
        "identifier": "VALEN@Example.com", "password": "secreto123"})
    assert res.status_code == 200


def test_login_con_clave_email_sigue_funcionando(client):
    register(client, "valen")
    res = client.post("/api/auth/login", json={
        "email": "valen@example.com", "password": "secreto123"})
    assert res.status_code == 200


def test_login_con_usuario_inexistente_o_clave_mala(client):
    register(client, "valen")
    for identifier, password in (("nadie", "secreto123"), ("valen", "incorrecta")):
        res = client.post("/api/auth/login", json={
            "identifier": identifier, "password": password})
        assert res.status_code == 401
