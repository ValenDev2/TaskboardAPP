from datetime import datetime, timedelta, timezone
import bcrypt
from jose import JWTError, jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from server.config import settings
from server.database import get_db
from server.models.user import User

# HTTPBearer muestra en Swagger un simple campo de texto para pegar el token,
# en vez del formulario de usuario/contraseña que pide OAuth2PasswordBearer
bearer_scheme = HTTPBearer()


def hash_password(password: str) -> str:
    """Convierte una contraseña en texto plano a un hash seguro."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Compara una contraseña con su hash - devuelve True si coinciden."""
    return bcrypt.checkpw(
        plain_password.encode("utf-8"),
        hashed_password.encode("utf-8")
    )


# Hash de relleno: si el usuario no existe igual se hace un bcrypt, asi responder
# "usuario inexistente" no es mas rapido que "contrasena incorrecta" (no filtra cuentas).
DUMMY_HASH = hash_password("relleno-para-igualar-tiempos")


def create_access_token(user_id: int) -> str:
    """Crea un token JWT con el ID del usuario adentro."""
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    payload = {"sub": str(user_id), "exp": expire}
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db)
) -> User:
    """Valida el token y devuelve el usuario actual. Error 401 si es inválido."""
    token = credentials.credentials
    credentials_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Token inválido o expirado",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        user_id: str = payload.get("sub")
        if user_id is None:
            raise credentials_error
    except JWTError:
        raise credentials_error

    user = db.query(User).filter(User.id == int(user_id)).first()
    if user is None:
        raise credentials_error
    return user
