# schemas/activity.py - Respuestas del feed y de las notificaciones

from datetime import datetime

from pydantic import BaseModel


class ActivityOut(BaseModel):
    id: int
    type: str
    text: str
    task_id: int | None
    actor_username: str | None
    created_at: datetime

    model_config = {"from_attributes": True}


class NotificationOut(BaseModel):
    id: int
    type: str
    text: str
    project_id: int
    project_name: str | None
    task_id: int | None
    read: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class NotificationList(BaseModel):
    unread_count: int
    items: list[NotificationOut]
