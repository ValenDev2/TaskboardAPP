# models/task.py - Tabla de tareas

from sqlalchemy import Column, Integer, String, ForeignKey, DateTime, Date
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from server.database import Base

TASK_STATUSES = ["backlog", "in_progress", "in_review", "done"]

class Task(Base):
    __tablename__ = "tasks"

    id          = Column(Integer, primary_key=True, index=True)
    project_id  = Column(Integer, ForeignKey("projects.id"), nullable=False)
    created_by  = Column(Integer, ForeignKey("users.id"), nullable=False)
    title       = Column(String, nullable=False)
    description = Column(String, nullable=True)
    status      = Column(String, nullable=False, default="backlog")
    # Responsable de la tarea (nullable: puede estar sin asignar) y fecha limite
    assignee_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    due_date    = Column(Date, nullable=True)
    created_at  = Column(DateTime, server_default=func.now())
    updated_at  = Column(DateTime, server_default=func.now(), onupdate=func.now())

    project  = relationship("Project", back_populates="tasks")
    # Hay dos claves foraneas hacia users (created_by y assignee_id): se aclara cual usa cada relacion
    creator  = relationship("User", foreign_keys=[created_by], back_populates="tasks_created")
    assignee = relationship("User", foreign_keys=[assignee_id])

    # al borrar la tarea se borran sus comentarios
    comments = relationship("Comment", back_populates="task", cascade="all, delete-orphan",
                            order_by="Comment.id")

    @property
    def comments_count(self):
        return len(self.comments)

    @property
    def assignee_username(self):
        return self.assignee.username if self.assignee else None
