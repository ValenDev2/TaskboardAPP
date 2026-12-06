# schemas/task.py - Validación de datos de tareas

from datetime import date, datetime
from typing import Optional

from pydantic import BaseModel, Field, field_validator

# Los únicos estados válidos - coinciden con las columnas del tablero
VALID_STATUSES = {"backlog", "in_progress", "in_review", "done"}


def _titulo_valido(v: str) -> str:
    v = v.strip()
    if not v:
        raise ValueError("El título no puede estar vacío")
    return v


class TaskCreate(BaseModel):
    """Lo que el cliente manda para crear una tarea."""
    title: str = Field(max_length=200)
    description: Optional[str] = Field(default=None, max_length=2000)
    status: str = "backlog"
    due_date: Optional[date] = None

    @field_validator("title")
    @classmethod
    def titulo_no_vacio(cls, v: str) -> str:
        return _titulo_valido(v)

    @field_validator("status")
    @classmethod
    def status_valido(cls, v: str) -> str:
        if v not in VALID_STATUSES:
            raise ValueError(f"status debe ser uno de: {VALID_STATUSES}")
        return v


class TaskUpdate(BaseModel):
    """Edición parcial: solo se cambian los campos que el cliente manda.

    Mandar description o due_date con valor null los borra; omitirlos los deja igual.
    """
    title: Optional[str] = Field(default=None, max_length=200)
    description: Optional[str] = Field(default=None, max_length=2000)
    due_date: Optional[date] = None

    @field_validator("title")
    @classmethod
    def titulo_no_vacio(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            raise ValueError("El título no puede ser null")
        return _titulo_valido(v)


class TaskUpdateStatus(BaseModel):
    """Lo que el cliente manda para mover una tarea entre columnas."""
    status: str

    @field_validator("status")
    @classmethod
    def status_valido(cls, v: str) -> str:
        if v not in VALID_STATUSES:
            raise ValueError(f"status debe ser uno de: {VALID_STATUSES}")
        return v


class TaskAssign(BaseModel):
    """Asignar la tarea a un usuario; user_id null la deja sin responsable."""
    user_id: Optional[int] = None


class TaskOut(BaseModel):
    """Lo que el servidor devuelve al consultar tareas."""
    id: int
    project_id: int
    created_by: int
    title: str
    description: Optional[str]
    status: str
    assignee_id: Optional[int] = None
    assignee_username: Optional[str] = None
    due_date: Optional[date] = None
    comments_count: int = 0
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
