# routers/auth.py - Endpoints de autenticación
#
# POST /auth/register → crea un usuario nuevo
# POST /auth/login    → devuelve un token JWT
# GET  /auth/me       → devuelve el usuario actual (requiere token)

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from server.database import get_db
from server.models.user import User
from server.schemas.user import UserCreate, UserLogin, UserOut, TokenOut
from server.auth import DUMMY_HASH, hash_password, verify_password, create_access_token, get_current_user
from server import ratelimit

# APIRouter agrupa endpoints relacionados - como un mini-app dentro de la app
router = APIRouter()


@router.post("/register", response_model=TokenOut, status_code=201)
def register(user_data: UserCreate, request: Request, db: Session = Depends(get_db)):
    """Registra un usuario nuevo y devuelve su token."""

    if not ratelimit.is_local(request):
        ip = ratelimit.client_ip(request)
        ratelimit.raise_if_limited((ratelimit.register_by_ip, ip))
        ratelimit.register_by_ip.add(ip)

    # Verificar que el email no esté en uso (sin distinguir mayúsculas)
    if db.query(User).filter(func.lower(User.email) == user_data.email).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El email ya está registrado"
        )

    # Verificar que el username no esté en uso (sin distinguir mayúsculas)
    if db.query(User).filter(func.lower(User.username) == user_data.username.lower()).first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El nombre de usuario ya está en uso"
        )

    # Crear el usuario - hashear la contraseña antes de guardarla
    new_user = User(
        username=user_data.username,
        email=user_data.email,
        password_hash=hash_password(user_data.password)
    )
    db.add(new_user)
    try:
        db.commit()
    except IntegrityError:
        # Dos registros simultaneos: la restriccion unique de la DB es la ultima defensa
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El email o el nombre de usuario ya están en uso"
        )
    db.refresh(new_user)  # actualiza el objeto con el id asignado por la DB

    token = create_access_token(new_user.id)
    return {"access_token": token, "token_type": "bearer", "user": new_user}


@router.post("/login", response_model=TokenOut)
def login(credentials: UserLogin, request: Request, db: Session = Depends(get_db)):
    """Verifica credenciales (email o usuario + contraseña) y devuelve un token JWT."""

    identifier = credentials.identifier.strip().lower()
    limitado = not ratelimit.is_local(request)
    ip = ratelimit.client_ip(request)
    pareja = f"{ip}|{identifier}"
    if limitado:
        ratelimit.raise_if_limited((ratelimit.login_by_ip, ip), (ratelimit.login_by_pair, pareja))

    # Los usernames no pueden tener "@", asi que si lo tiene es un email
    if "@" in identifier:
        user = db.query(User).filter(func.lower(User.email) == identifier).first()
    else:
        user = db.query(User).filter(func.lower(User.username) == identifier).first()

    # Mismo mensaje para usuario inexistente y contraseña incorrecta - no dar pistas
    # Si el usuario no existe se compara contra un hash de relleno, para tardar lo mismo
    coincide = verify_password(credentials.password, user.password_hash if user else DUMMY_HASH)
    if not user or not coincide:
        if limitado:
            ratelimit.login_by_ip.add(ip)
            ratelimit.login_by_pair.add(pareja)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuario/email o contraseña incorrectos"
        )

    ratelimit.login_by_pair.clear(pareja)
    token = create_access_token(user.id)
    return {"access_token": token, "token_type": "bearer", "user": user}


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)):
    """Devuelve el perfil del usuario autenticado."""
    return current_user
