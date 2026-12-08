# db_migrate.py - Aplica las migraciones de la base al arrancar la app
#
# Antes la app usaba Base.metadata.create_all(), que solo crea tablas nuevas y nunca
# modifica las existentes. Ahora el esquema lo manejan las migraciones de Alembic
# (carpeta migrations/): cada cambio de tablas es un archivo versionado.

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, text

from server.database import engine

ROOT = Path(__file__).resolve().parent.parent


def alembic_config() -> Config:
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "migrations"))
    return config


# Numero fijo y arbitrario que identifica el candado de migraciones en PostgreSQL
MIGRATION_LOCK_ID = 727274


def _migrate() -> None:
    config = alembic_config()
    tables = set(inspect(engine).get_table_names())

    # Base creada antes de usar Alembic (con create_all): ya tiene las tablas pero no
    # el registro de versiones. Se la marca como "al dia" en vez de recrear las tablas.
    if "users" in tables and "alembic_version" not in tables:
        command.stamp(config, "0001")

    command.upgrade(config, "head")


def run_migrations() -> None:
    """Aplica las migraciones pendientes. Es seguro llamarla desde varias replicas a la vez.

    En Kubernetes (o con varios workers) arrancan varios procesos juntos y cada uno migra.
    Sobre una base vacia se pisarian creando las mismas tablas. En PostgreSQL se toma un
    candado de sesion (advisory lock): migra uno, los demas esperan y despues encuentran
    todo al dia. Si el proceso muere, PostgreSQL suelta el candado solo.
    """
    if engine.dialect.name != "postgresql":
        _migrate()
        return

    with engine.connect() as lock_conn:
        lock_conn.execute(text("SELECT pg_advisory_lock(:id)"), {"id": MIGRATION_LOCK_ID})
        try:
            _migrate()
        finally:
            lock_conn.execute(text("SELECT pg_advisory_unlock(:id)"), {"id": MIGRATION_LOCK_ID})
            lock_conn.commit()
