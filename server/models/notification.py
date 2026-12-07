# models/notification.py - Avisos dentro de la app (la campanita)
#
# Una fila por persona avisada. "read" pasa a True cuando la abre o marca todo.

from sqlalchemy import Boolean, Column, Integer, String, ForeignKey, DateTime
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from server.database import Base


class Notification(Base):
    __tablename__ = "notifications"

    id         = Column(Integer, primary_key=True, index=True)
    user_id    = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    project_id = Column(Integer, ForeignKey("projects.id"), nullable=False)
    task_id    = Column(Integer, nullable=True)
    type       = Column(String, nullable=False)
    text       = Column(String, nullable=False)
    read       = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, server_default=func.now())

    user    = relationship("User")
    project = relationship("Project", back_populates="notifications")

    @property
    def project_name(self):
        return self.project.name if self.project else None
