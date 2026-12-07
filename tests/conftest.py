# conftest.py - Configuracion compartida de los tests
#
# Las variables de entorno se fijan ANTES de importar la app, porque
# server.config las lee una sola vez al importarse. Cada test arranca con
# una base de datos vacia.

import os
import tempfile

_tmp = tempfile.mkdtemp()
# Por defecto SQLite temporal. Con TEST_DATABASE_URL se prueba contra otra base (ej. Postgres).
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", f"sqlite:///{_tmp}/test.db")
os.environ["SECRET_KEY"] = "clave-solo-para-tests-de-al-menos-32-caracteres"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from server.database import Base, engine  # noqa: E402
from server.main import app  # noqa: E402


@pytest.fixture(autouse=True)
def clean_rate_limits():
    from server import ratelimit
    ratelimit.reset_all()
    yield


@pytest.fixture(autouse=True)
def clean_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture
def client():
    return TestClient(app)


def register(client, username):
    """Registra un usuario y devuelve los headers de autenticacion."""
    res = client.post("/api/auth/register", json={
        "username": username,
        "email": f"{username}@example.com",
        "password": "secreto123",
    })
    assert res.status_code == 201, res.text
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


@pytest.fixture
def owner(client):
    return register(client, "duenio")


@pytest.fixture
def member(client):
    return register(client, "miembro")


@pytest.fixture
def project(client, owner, member):
    """Proyecto creado por el owner, con 'member' ya unido por invitacion."""
    res = client.post("/api/projects", json={"name": "Proyecto de prueba"}, headers=owner)
    project_id = res.json()["id"]
    code = client.post(f"/api/projects/{project_id}/invite", headers=owner).json()["code"]
    client.post("/api/projects/join", json={"code": code}, headers=member)
    return project_id


@pytest.fixture
def task(client, owner, project):
    """Tarea en backlog creada por el owner."""
    res = client.post(f"/api/projects/{project}/tasks",
                      json={"title": "Tarea de prueba"}, headers=owner)
    return res.json()["id"]
