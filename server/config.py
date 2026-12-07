# config.py - Toda la configuración de la app vive acá
# pydantic-settings lee automáticamente las variables del archivo .env

from pydantic_settings import BaseSettings

DEFAULT_SECRET_KEY = "dev-secret-key-cambiar-en-produccion"
MIN_SECRET_LENGTH = 32


def check_secret_key(secret_key: str, database_url: str) -> None:
    """Corta el arranque si la app usa una base "real" con una clave de juguete.

    Con SQLite (desarrollo y tests) se acepta cualquier clave. Con cualquier otra base
    (PostgreSQL en Render, Neon, Docker) la clave tiene que ser propia y larga, porque
    quien la conozca puede fabricar tokens y entrar como cualquier usuario.
    El mensaje nunca incluye el valor de la clave.
    """
    if database_url.strip().lower().startswith("sqlite"):
        return
    if secret_key == DEFAULT_SECRET_KEY or len(secret_key) < MIN_SECRET_LENGTH:
        raise RuntimeError(
            "SECRET_KEY insegura: con una base que no es SQLite hace falta una clave propia de "
            f"al menos {MIN_SECRET_LENGTH} caracteres (no la de desarrollo). Generá una con: "
            'python -c "import secrets; print(secrets.token_urlsafe(48))"'
        )


class Settings(BaseSettings):
    # Estos nombres tienen que coincidir EXACTAMENTE con los del .env
    SECRET_KEY: str = "dev-secret-key-cambiar-en-produccion"
    ALGORITHM: str = "HS256"  # Algoritmo para firmar los tokens JWT
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 10080  # 7 días

    DATABASE_URL: str = "sqlite:///./taskboard.db"

    # Cabecera de la que sale la IP real del cliente, para el limite de intentos.
    # Vacia = se usa la IP de la conexion (o el ultimo valor de X-Forwarded-For).
    # En Render hay que poner True-Client-IP: alli X-Forwarded-For trae IPs del proxy.
    CLIENT_IP_HEADER: str = ""

    # Le dice a pydantic que lea el archivo .env
    model_config = {"env_file": ".env"}

# Instancia única que se importa en todo el proyecto
# Uso: from server.config import settings  →  settings.SECRET_KEY
settings = Settings()
check_secret_key(settings.SECRET_KEY, settings.DATABASE_URL)
