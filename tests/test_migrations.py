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
from server.db_migrate import alembic_config

TABLAS = {"users", "projects", "project_members", "tasks", "invitations"}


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
