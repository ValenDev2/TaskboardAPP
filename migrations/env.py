# env.py - Le dice a Alembic a que base conectarse y cuales son los modelos.

from alembic import context
from sqlalchemy import create_engine

import server.models  # noqa: F401  (registra todas las tablas en Base.metadata)
from server.database import Base, database_url, engine

config = context.config
target_metadata = Base.metadata


def _url() -> str:
    # Los tests pasan su propia URL; en la app se usa la de DATABASE_URL
    return config.get_main_option("sqlalchemy.url") or database_url


def run_migrations_offline() -> None:
    """Genera el SQL sin conectarse (alembic upgrade head --sql)."""
    context.configure(url=_url(), target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    override = config.get_main_option("sqlalchemy.url")
    # Con una URL explicita (tests) se usa un engine propio; si no, el de la app
    connectable = create_engine(override) if override else engine
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()
    if override:
        connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
