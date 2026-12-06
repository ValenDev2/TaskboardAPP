# database.py - Configura la conexion con la base de datos
#
# SQLAlchemy es un ORM (Object Relational Mapper):
# te deja trabajar con la DB usando clases Python en vez de SQL crudo.
# Ejemplo: en vez de  SELECT * FROM users  escribis  db.query(User).all()
#
# Funciona con SQLite (desarrollo local) y con PostgreSQL (Docker, Render,
# Kubernetes). Se elige solo segun el valor de DATABASE_URL.

from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ArgumentError
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from server.config import settings


def normalize_database_url(raw: str) -> str:
    """Limpia y valida DATABASE_URL.

    Tolera lo que suele salir de un copy-paste (comillas, espacios, "psql '...'" o
    "DATABASE_URL=...") y fija el driver psycopg2 para PostgreSQL. Render entrega
    "postgres://" y otros proveedores "postgresql://"; se fija el driver de forma
    explicita para no depender del que traiga por defecto la version de SQLAlchemy.
    """
    url = (raw or "").strip()
    if url.lower().startswith("psql "):
        url = url[5:].strip()
    if url.upper().startswith("DATABASE_URL="):
        url = url.split("=", 1)[1].strip()
    url = url.strip("\"'").strip()

    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            url = "postgresql+psycopg2://" + url[len(prefix):]
            break

    try:
        make_url(url)
    except ArgumentError:
        # Nunca se imprime el valor: puede contener la contrasena
        raise RuntimeError(
            "DATABASE_URL no tiene formato de URL valido. Debe verse como "
            "postgresql://usuario:clave@host/base (sin comillas, sin 'psql' y sin "
            "'DATABASE_URL=' adelante) o sqlite:///./taskboard.db. "
            f"Valor recibido: {len(raw or '')} caracteres, empieza con {(raw or '')[:6]!r}."
        ) from None
    return url


database_url = normalize_database_url(settings.DATABASE_URL)

# check_same_thread=False es necesario solo para SQLite con FastAPI.
# Postgres no lo entiende y falla si se lo pasamos.
connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}

# pool_pre_ping verifica que la conexion siga viva antes de usarla.
# Evita errores cuando Postgres reinicia o una conexion queda inactiva.
engine = create_engine(
    database_url,
    connect_args=connect_args,
    pool_pre_ping=True,
)

# SessionLocal es la "fabrica" que crea sesiones de DB
# Cada request del cliente abre una sesion y la cierra al terminar
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base es la clase padre de todos los modelos (tablas)
# Cuando un modelo hereda de Base, SQLAlchemy sabe que es una tabla
class Base(DeclarativeBase):
    pass

# get_db es un generador que FastAPI usa como dependencia
# Cada endpoint que lo necesite recibe una sesion limpia y la cierra sola
def get_db():
    db = SessionLocal()
    try:
        yield db        # yield = "aca esta tu sesion, usala"
    finally:
        db.close()      # siempre se cierra, incluso si hay error
