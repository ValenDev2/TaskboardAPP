# db_migrate.py - Aplica las migraciones de la base al arrancar la app
#
# Antes la app usaba Base.metadata.create_all(), que solo crea tablas nuevas y nunca
# modifica las existentes. Ahora el esquema lo manejan las migraciones de Alembic
# (carpeta migrations/): cada cambio de tablas es un archivo versionado.

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

from server.database import engine

ROOT = Path(__file__).resolve().parent.parent


def alembic_config() -> Config:
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "migrations"))
    return config


def run_migrations() -> None:
    config = alembic_config()
    tables = set(inspect(engine).get_table_names())

    # Base creada antes de usar Alembic (con create_all): ya tiene las tablas pero no
    # el registro de versiones. Se la marca como "al dia" en vez de recrear las tablas.
    if "users" in tables and "alembic_version" not in tables:
        command.stamp(config, "0001")

    command.upgrade(config, "head")
