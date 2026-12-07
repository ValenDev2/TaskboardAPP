# routers/activity.py - Feed de actividad y notificaciones
#
# GET  /projects/{id}/activity   → ultimos eventos del proyecto (cualquier miembro)
# GET  /notifications            → mis avisos + cuantos no lei
# POST /notifications/read-all   → marcar todos como leidos
# POST /notifications/{id}/read  → marcar uno como leido (solo si es mio)

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session, joinedload

from server.auth import get_current_user
from server.database import get_db
from server.models.activity import Activity
from server.models.member import ProjectMember
from server.models.notification import Notification
from server.models.user import User
from server.schemas.activity import ActivityOut, NotificationList, NotificationOut

router = APIRouter()


@router.get("/projects/{project_id}/activity", response_model=list[ActivityOut])
def project_activity(
    project_id: int,
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    is_member = db.query(ProjectMember).filter(
        ProjectMember.project_id == project_id,
        ProjectMember.user_id == current_user.id
    ).first()
    if not is_member:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Proyecto no encontrado")
    return (
        db.query(Activity)
        .options(joinedload(Activity.actor))
        .filter(Activity.project_id == project_id)
        .order_by(Activity.id.desc())
        .limit(limit)
        .all()
    )


@router.get("/notifications", response_model=NotificationList)
def my_notifications(
    limit: int = Query(30, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    items = (
        db.query(Notification)
        .options(joinedload(Notification.project))
        .filter(Notification.user_id == current_user.id)
        .order_by(Notification.id.desc())
        .limit(limit)
        .all()
    )
    unread = db.query(Notification).filter(
        Notification.user_id == current_user.id, Notification.read.is_(False)
    ).count()
    return NotificationList(
        unread_count=unread,
        items=[NotificationOut.model_validate(n) for n in items],
    )


@router.post("/notifications/read-all", status_code=204)
def read_all(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    db.query(Notification).filter(
        Notification.user_id == current_user.id, Notification.read.is_(False)
    ).update({Notification.read: True})
    db.commit()


@router.post("/notifications/{notification_id}/read", status_code=204)
def read_one(
    notification_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    n = db.query(Notification).filter(
        Notification.id == notification_id, Notification.user_id == current_user.id
    ).first()
    if not n:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Aviso no encontrado")
    n.read = True
    db.commit()
