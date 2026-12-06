# schemas/project.py - Validación de datos de proyectos

from pydantic import BaseModel, Field, field_validator
from datetime import datetime
from typing import Optional


class ProjectCreate(BaseModel):
    """Lo que el cliente manda para crear un proyecto."""
    name: str
    description: Optional[str] = None


class ProjectUpdate(BaseModel):
    """Edición parcial del proyecto: solo se cambian los campos que se mandan."""
    name: Optional[str] = Field(default=None, max_length=100)
    description: Optional[str] = Field(default=None, max_length=500)

    @field_validator("name")
    @classmethod
    def nombre_valido(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            raise ValueError("El nombre no puede ser null")
        v = v.strip()
        if not v:
            raise ValueError("El nombre no puede estar vacío")
        return v


class ProjectOut(BaseModel):
    """Lo que el servidor devuelve al consultar un proyecto."""
    id: int
    name: str
    description: Optional[str]
    owner_id: int
    created_at: datetime
    # rol del usuario actual en este proyecto - útil para el frontend
    # (para saber si mostrar botones de owner o no)
    my_role: Optional[str] = None

    model_config = {"from_attributes": True}


class InvitationOut(BaseModel):
    """Lo que el servidor devuelve al crear una invitación."""
    id: int
    code: str
    status: str

    model_config = {"from_attributes": True}


class JoinProjectRequest(BaseModel):
    """Lo que el cliente manda para unirse a un proyecto con un código."""
    code: str


class MemberOut(BaseModel):
    """Un integrante del proyecto, para listar el equipo."""
    user_id: int
    username: str
    role: str
    joined_at: Optional[datetime] = None
