# services/activity.py - Registra eventos del proyecto y avisa a quien corresponda
#
# Los routers llaman a record() justo ANTES de db.commit(): el cambio y su aviso
# se guardan juntos o no se guarda ninguno.

from server.models.activity import Activity
from server.models.notification import Notification

STATUS_LABELS = {
    "backlog": "Backlog",
    "in_progress": "En curso",
    "in_review": "En revisión",
    "done": "Hecho",
}


def status_label(status: str) -> str:
    return STATUS_LABELS.get(status, status)


def record(db, project_id, actor, type, text, task_id=None, notify=(), notify_text=None):
    """Anota el evento en el feed y crea un aviso para cada persona de `notify`.

    `notify` es una lista de ids de usuario; se ignoran los repetidos, los None y
    a quien hizo la accion (nadie necesita un aviso de lo que hizo uno mismo).
    `notify_text` permite que el aviso diga algo distinto al feed.
    """
    db.add(Activity(project_id=project_id, actor_id=actor.id, type=type, task_id=task_id, text=text))
    for user_id in {u for u in notify if u is not None and u != actor.id}:
        db.add(Notification(user_id=user_id, project_id=project_id, task_id=task_id, type=type, text=notify_text or text))
