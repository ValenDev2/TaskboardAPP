# La misma aplicacion sirve la API y el frontend.

def test_healthz(client):
    res = client.get("/healthz")
    assert res.status_code == 200 and res.json() == {"status": "ok"}


def test_la_raiz_sirve_el_frontend(client):
    res = client.get("/")
    assert res.status_code == 200
    assert "text/html" in res.headers["content-type"]


def test_los_assets_del_frontend_se_sirven(client):
    assert client.get("/js/api.js").status_code == 200
    assert client.get("/css/style.css").status_code == 200


def test_la_documentacion_de_la_api_esta_bajo_api(client):
    assert client.get("/api/docs").status_code == 200
