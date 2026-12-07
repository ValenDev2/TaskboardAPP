# models/activity.py - Feed de actividad de un proyecto
#
# Cada evento (tarea creada, movida, asignada, comentario, etc.) deja una fila.
# El texto ya queda armado ("Ana movio X a En revision") para que siga leyendose
# bien aunque despues se borre la tarea o se cambie el nombre de usuario.
# task_id es un entero suelto, sin clave foranea: la tarea puede borrarse y el
# historial se conserva.

from sqlalchemy import Column, Integer, String, ForeignKey, DateTime
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from server.database import Base


class Activity(Base):
    __tablename__ = "activities"

    id         = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False, index=True)
    actor_id   = Column(Integer, ForeignKey("users.id"), nullable=True)
    type       = Column(String, nullable=False)
    task_id    = Column(Integer, nullable=True)
    text       = Column(String, nullable=False)
    created_at = Column(DateTime, server_default=func.now())

    project = relationship("Project", back_populates="activities")
    actor   = relationship("User")

    @property
    def actor_username(self):
        return self.actor.username if self.actor else None
