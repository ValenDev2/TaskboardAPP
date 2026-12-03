# database.py - Configura la conexion con la base de datos
#
# SQLAlchemy es un ORM (Object Relational Mapper):
# te deja trabajar con la DB usando clases Python en vez de SQL crudo.
# Ejemplo: en vez de  SELECT * FROM users  escribis  db.query(User).all()
#
# Funciona con SQLite (desarrollo local) y con PostgreSQL (Docker, Render,
# Kubernetes). Se elige solo segun el valor de DATABASE_URL.

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from server.config import settings

database_url = settings.DATABASE_URL

# Render entrega "postgres://" y otros proveedores "postgresql://".
# Se fija el driver (psycopg2) de forma explicita: asi no depende del driver
# por defecto de la version de SQLAlchemy instalada.
for prefix in ("postgres://", "postgresql://"):
    if database_url.startswith(prefix):
        database_url = "postgresql+psycopg2://" + database_url[len(prefix):]
        break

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
