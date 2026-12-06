# schemas/comment.py - Validación de comentarios

from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class CommentCreate(BaseModel):
    body: str = Field(max_length=1000)

    @field_validator("body")
    @classmethod
    def no_vacio(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("El comentario no puede estar vacío")
        return v


class CommentOut(BaseModel):
    id: int
    task_id: int
    user_id: int
    username: str
    body: str
    created_at: datetime

    model_config = {"from_attributes": True}
