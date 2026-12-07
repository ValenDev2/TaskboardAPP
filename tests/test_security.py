# Seguridad: limite de intentos, cabeceras, clave secreta y login sin pistas.

import pytest
from fastapi.testclient import TestClient

from server import ratelimit
from server.config import check_secret_key
from server.main import app
from tests.conftest import register


def login(client, identifier, password, ip=None):
    headers = {"X-Forwarded-For": ip} if ip else {}
    return client.post("/api/auth/login", json={"identifier": identifier, "password": password}, headers=headers)


# -- Limite de intentos de login --

def test_cinco_fallos_contra_una_cuenta_bloquean_el_sexto_intento(client):
    register(client, "valen")
    for _ in range(5):
        assert login(client, "valen", "incorrecta1").status_code == 401
    res = login(client, "valen", "incorrecta1")
    assert res.status_code == 429
    assert "Demasiados intentos" in res.json()["detail"]
    assert int(res.headers["Retry-After"]) > 0


def test_con_el_limite_alcanzado_ni_la_contrasena_correcta_entra(client):
    register(client, "valen")
    for _ in range(5):
        login(client, "valen", "incorrecta1")
    assert login(client, "valen", "secreto123").status_code == 429


def test_no_se_puede_dejar_afuera_a_otra_persona_desde_otra_ip(client):
    register(client, "valen")
    for _ in range(6):
        login(client, "valen", "incorrecta1", ip="9.9.9.9")
    # Otra IP (la persona real) entra sin problema
    assert login(client, "valen", "secreto123", ip="8.8.8.8").status_code == 200


def test_un_login_correcto_reinicia_el_contador_de_esa_cuenta(client):
    register(client, "valen")
    for _ in range(4):
        login(client, "valen", "incorrecta1")
    assert login(client, "valen", "secreto123").status_code == 200
    for _ in range(4):
        assert login(client, "valen", "incorrecta1").status_code == 401


def test_el_limite_por_ip_frena_a_quien_prueba_muchas_cuentas(client):
    for i in range(20):
        assert login(client, f"cuenta{i}", "incorrecta1", ip="7.7.7.7").status_code == 401
    assert login(client, "cuenta99", "incorrecta1", ip="7.7.7.7").status_code == 429
    assert login(client, "cuenta99", "incorrecta1", ip="6.6.6.6").status_code == 401


def test_solo_cuenta_la_ultima_ip_de_x_forwarded_for(client):
    """Quien llama puede inventar las primeras IPs; la ultima la agrego el proxy."""
    register(client, "valen")
    for i in range(5):
        login(client, "valen", "incorrecta1", ip=f"10.0.0.{i}, 5.5.5.5")
    assert login(client, "valen", "incorrecta1", ip="10.9.9.9, 5.5.5.5").status_code == 429


def desde(host):
    """Cliente de pruebas cuya conexion parece venir de `host` (sin proxy)."""
    async def wrapper(scope, receive, send):
        if scope["type"] == "http":
            scope = {**scope, "client": (host, 50000)}
        await app(scope, receive, send)
    return TestClient(wrapper)


def test_desde_la_propia_maquina_no_hay_limite():
    local = desde("127.0.0.1")
    register(local, "valen")
    for _ in range(8):
        assert login(local, "valen", "incorrecta1").status_code == 401


# -- Limite de registros --

def test_diez_registros_por_hora_desde_una_ip(client):
    for i in range(10):
        res = client.post("/api/auth/register", json={
            "username": f"user{i}", "email": f"u{i}@example.com", "password": "secreto123"})
        assert res.status_code == 201
    res = client.post("/api/auth/register", json={
        "username": "user11", "email": "u11@example.com", "password": "secreto123"})
    assert res.status_code == 429
    otra_ip = client.post("/api/auth/register", headers={"X-Forwarded-For": "4.4.4.4"}, json={
        "username": "user12", "email": "u12@example.com", "password": "secreto123"})
    assert otra_ip.status_code == 201


# -- El contador en si --

def test_los_eventos_viejos_salen_de_la_ventana(monkeypatch):
    ahora = [1000.0]
    monkeypatch.setattr(ratelimit.time, "monotonic", lambda: ahora[0])
    limiter = ratelimit.RateLimiter(max_events=2, window_seconds=60)
    limiter.add("k")
    limiter.add("k")
    assert limiter.retry_after("k") == 60
    ahora[0] += 30
    assert limiter.retry_after("k") == 30
    ahora[0] += 31
    assert limiter.retry_after("k") == 0


def test_el_contador_no_guarda_claves_sin_limite(monkeypatch):
    monkeypatch.setattr(ratelimit, "MAX_KEYS", 50)
    limiter = ratelimit.RateLimiter(max_events=1, window_seconds=60)
    ahora = [0.0]
    monkeypatch.setattr(ratelimit.time, "monotonic", lambda: ahora[0])
    for i in range(50):
        limiter.add(f"k{i}")
    ahora[0] += 120  # todos vencieron
    limiter.add("nueva")
    assert list(limiter._events) == ["nueva"]


# -- Login sin pistas --

def test_usuario_inexistente_y_contrasena_incorrecta_responden_igual(client):
    register(client, "valen")
    a = login(client, "valen", "incorrecta1")
    b = login(client, "nadie", "incorrecta1")
    assert a.status_code == b.status_code == 401
    assert a.json() == b.json()


def test_con_usuario_inexistente_igual_se_hace_el_bcrypt(client, monkeypatch):
    llamadas = []
    import server.routers.auth as auth_router
    original = auth_router.verify_password
    monkeypatch.setattr(auth_router, "verify_password", lambda p, h: llamadas.append(h) or original(p, h))
    login(client, "nadie", "incorrecta1")
    assert llamadas == [auth_router.DUMMY_HASH]


def test_contrasena_de_registro_de_al_menos_8_caracteres(client):
    base = {"username": "valen", "email": "valen@example.com"}
    assert client.post("/api/auth/register", json={**base, "password": "1234567"}).status_code == 422
    assert client.post("/api/auth/register", json={**base, "password": "12345678"}).status_code == 201


def test_login_rechaza_contrasenas_gigantes(client):
    assert login(client, "valen", "x" * 129).status_code == 422


# -- Cabeceras --

def test_cabeceras_de_seguridad_en_la_pagina_y_en_la_api(client):
    for path in ("/healthz", "/", "/api/auth/me"):
        h = client.get(path).headers
        assert h["x-content-type-options"] == "nosniff"
        assert h["x-frame-options"] == "DENY"
        assert h["referrer-policy"] == "strict-origin-when-cross-origin"
        assert "frame-ancestors 'none'" in h["content-security-policy"]
        assert "object-src 'none'" in h["content-security-policy"]


def test_la_api_no_se_guarda_en_cache(client):
    assert client.get("/api/auth/me").headers["cache-control"] == "no-store"
    assert "cache-control" not in client.get("/healthz").headers


def test_swagger_queda_sin_csp_para_poder_cargar_su_cdn(client):
    assert "content-security-policy" not in client.get("/api/docs").headers


def test_hsts_solo_cuando_la_conexion_es_https(client):
    assert "strict-transport-security" not in client.get("/healthz").headers
    h = client.get("/healthz", headers={"X-Forwarded-Proto": "https"}).headers
    assert h["strict-transport-security"] == "max-age=31536000"


# -- Clave secreta --

def test_con_sqlite_se_acepta_cualquier_clave():
    check_secret_key("corta", "sqlite:///./taskboard.db")


@pytest.mark.parametrize("clave", ["dev-secret-key-cambiar-en-produccion", "corta", ""])
def test_con_postgres_una_clave_debil_corta_el_arranque(clave):
    with pytest.raises(RuntimeError) as err:
        check_secret_key(clave, "postgresql+psycopg2://u:p@host/db")
    assert "SECRET_KEY" in str(err.value)
    if clave:
        assert clave not in str(err.value)


def test_con_postgres_una_clave_larga_y_propia_es_valida():
    check_secret_key("k" * 48, "postgresql+psycopg2://u:p@host/db")


def test_con_un_proxy_en_el_medio_la_conexion_no_cuenta_como_local():
    """Detras de Render, el servidor ve la IP del proxy y el cliente real viene en X-Forwarded-For."""
    detras_del_proxy = desde("127.0.0.1")
    register(detras_del_proxy, "valen")
    for _ in range(5):
        login(detras_del_proxy, "valen", "incorrecta1", ip="3.3.3.3")
    assert login(detras_del_proxy, "valen", "incorrecta1", ip="3.3.3.3").status_code == 429


def test_con_client_ip_header_se_usa_esa_cabecera_aunque_x_forwarded_for_traiga_otra_ip(client, monkeypatch):
    """En Render X-Forwarded-For trae la IP del proxy (igual para todos): no sirve para distinguir personas."""
    from server.config import settings
    monkeypatch.setattr(settings, "CLIENT_IP_HEADER", "True-Client-IP")
    register(client, "valen")
    proxy = {"X-Forwarded-For": "172.16.0.1"}  # la misma para todos los usuarios
    for _ in range(5):
        client.post("/api/auth/login", json={"identifier": "valen", "password": "incorrecta1"},
                    headers={**proxy, "True-Client-IP": "1.1.1.1"})
    bloqueado = client.post("/api/auth/login", json={"identifier": "valen", "password": "incorrecta1"},
                            headers={**proxy, "True-Client-IP": "1.1.1.1"})
    otra_persona = client.post("/api/auth/login", json={"identifier": "valen", "password": "secreto123"},
                               headers={**proxy, "True-Client-IP": "2.2.2.2"})
    assert bloqueado.status_code == 429
    assert otra_persona.status_code == 200
