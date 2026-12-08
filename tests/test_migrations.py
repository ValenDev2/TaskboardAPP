# Verifica que las migraciones de Alembic y los modelos estan sincronizados.
# Si alguien cambia un modelo y olvida crear la migracion, este test falla.

import os
import tempfile

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text

from server.database import Base
from server.db_migrate import ROOT, alembic_config

TABLAS = {"users", "projects", "project_members", "tasks", "invitations", "comments",
         "activities", "notifications"}


@pytest.fixture
def url_vacia():
    """Base propia y vacia: SQLite temporal, o TEST_MIGRATIONS_URL (ej. Postgres)."""
    url = os.environ.get("TEST_MIGRATIONS_URL")
    if url:
        engine = create_engine(url)
        with engine.begin() as conn:
            conn.execute(text("DROP SCHEMA public CASCADE"))
            conn.execute(text("CREATE SCHEMA public"))
        engine.dispose()
        yield url
        return
    with tempfile.TemporaryDirectory() as tmp:
        yield f"sqlite:///{tmp}/migraciones.db"


def _config(url):
    config = alembic_config()
    config.set_main_option("sqlalchemy.url", url)
    return config


def test_upgrade_crea_todas_las_tablas(url_vacia):
    command.upgrade(_config(url_vacia), "head")
    engine = create_engine(url_vacia)
    assert TABLAS <= set(inspect(engine).get_table_names())
    engine.dispose()


def test_las_migraciones_coinciden_con_los_modelos(url_vacia):
    command.upgrade(_config(url_vacia), "head")
    engine = create_engine(url_vacia)
    with engine.connect() as conn:
        diferencias = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    engine.dispose()
    assert diferencias == [], f"Faltan migraciones para estos cambios: {diferencias}"


def test_downgrade_deja_la_base_vacia(url_vacia):
    config = _config(url_vacia)
    command.upgrade(config, "head")
    command.downgrade(config, "base")
    engine = create_engine(url_vacia)
    assert not (TABLAS & set(inspect(engine).get_table_names()))
    engine.dispose()


def test_la_migracion_0002_conserva_los_datos_existentes(url_vacia):
    """Una base con datos en 0001 sube a 0002 sin perder nada."""
    config = _config(url_vacia)
    command.upgrade(config, "0001")

    engine = create_engine(url_vacia)
    with engine.begin() as conn:
        conn.execute(text(
            "INSERT INTO users (id, username, email, password_hash) VALUES (1, 'ana', 'ana@x.com', 'h')"))
        conn.execute(text("INSERT INTO projects (id, name, owner_id) VALUES (1, 'P', 1)"))
        conn.execute(text(
            "INSERT INTO tasks (id, project_id, created_by, title, status) "
            "VALUES (1, 1, 1, 'Tarea vieja', 'backlog')"))

    command.upgrade(config, "head")

    with engine.connect() as conn:
        fila = conn.execute(text(
            "SELECT title, status, assignee_id, due_date FROM tasks WHERE id = 1")).one()
    engine.dispose()
    assert tuple(fila) == ("Tarea vieja", "backlog", None, None)


def test_varias_replicas_pueden_migrar_a_la_vez():
    """En Kubernetes arrancan varios pods juntos y cada uno aplica las migraciones.
    Con una base vacia, sin coordinacion se pisarian al crear las mismas tablas.
    Solo tiene sentido en PostgreSQL (SQLite no admite escrituras concurrentes asi)."""
    import threading

    from server.database import engine
    from server.db_migrate import run_migrations

    if engine.dialect.name != "postgresql":
        pytest.skip("necesita PostgreSQL (TEST_DATABASE_URL)")

    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))

    errores = []

    def arrancar_pod():
        try:
            run_migrations()
        except Exception as err:  # noqa: BLE001
            errores.append(repr(err))

    pods = [threading.Thread(target=arrancar_pod) for _ in range(4)]
    for pod in pods:
        pod.start()
    for pod in pods:
        pod.join(timeout=120)

    try:
        assert errores == []
        with engine.connect() as conn:
            version = conn.execute(text("SELECT version_num FROM alembic_version")).scalar()
        assert version == max(f.stem.split("_")[0] for f in (ROOT / "migrations" / "versions").glob("0*.py"))
        assert TABLAS <= set(inspect(engine).get_table_names())
    finally:
        with engine.begin() as conn:
            conn.execute(text("DROP SCHEMA public CASCADE"))
            conn.execute(text("CREATE SCHEMA public"))
