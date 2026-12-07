# schemas/user.py - Define qué datos se esperan y qué datos se devuelven
#
# Pydantic valida automáticamente los datos que llegan en los requests.
# Si el cliente manda un email sin "@", Pydantic lo rechaza antes
# de que llegue a tu código. Sin schemas, tendrías que validar todo a mano.
#
# Hay 3 schemas distintos para el usuario:
#   UserCreate  → datos que manda el cliente para registrarse
#   UserLogin   → datos que manda el cliente para hacer login
#   UserOut     → datos que el servidor devuelve (sin la contraseña)

from pydantic import AliasChoices, BaseModel, EmailStr, Field, field_validator


class UserCreate(BaseModel):
    """Lo que el cliente manda al registrarse."""
    # Sin "@" ni espacios: asi el login puede distinguir "usuario" de "email".
    username: str = Field(min_length=3, max_length=30, pattern=r"^[A-Za-z0-9_.-]+$")
    email: EmailStr   # EmailStr valida automáticamente que sea un email válido
    # bcrypt solo admite hasta 72 bytes, por eso el máximo
    password: str = Field(min_length=8, max_length=72)

    @field_validator("email")
    @classmethod
    def email_en_minusculas(cls, value):
        # "Valen@Mail.com" y "valen@mail.com" son la misma cuenta
        return value.strip().lower()


class UserLogin(BaseModel):
    """Lo que el cliente manda al hacer login: email O nombre de usuario."""
    # Tambien acepta la clave "email" para no romper clientes anteriores
    identifier: str = Field(min_length=1, max_length=254, validation_alias=AliasChoices("identifier", "email"))
    password: str = Field(max_length=128)


class UserOut(BaseModel):
    """Lo que el servidor devuelve - NUNCA incluir password_hash."""
    id: int
    username: str
    email: str

    # Esto le dice a Pydantic que puede leer atributos de objetos SQLAlchemy
    model_config = {"from_attributes": True}


class TokenOut(BaseModel):
    """Respuesta del login: el token y su tipo."""
    access_token: str
    token_type: str = "bearer"
    user: UserOut
