# Al importar todos los modelos aca, SQLAlchemy los registra
# y Base.metadata.create_all() puede crear todas las tablas de una vez.

from server.models.user import User
from server.models.project import Project
from server.models.member import ProjectMember
from server.models.task import Task
from server.models.invitation import Invitation
from server.models.comment import Comment
from server.models.activity import Activity
from server.models.notification import Notification

__all__ = ["User", "Project", "ProjectMember", "Task", "Invitation", "Comment",
           "Activity", "Notification"]
