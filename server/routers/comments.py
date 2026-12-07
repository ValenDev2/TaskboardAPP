# routers/comments.py - Comentarios en tareas
#
# GET    /tasks/{id}/comments   → listar (cualquier miembro del proyecto)
# POST   /tasks/{id}/comments   → comentar (cualquier miembro del proyecto)
# DELETE /comments/{id}         → borrar (su autor, o el owner del proyecto)

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from server.auth import get_current_user
from server.database import get_db
from server.models.comment import Comment
from server.models.member import ProjectMember
from server.models.task import Task
from server.models.user import User
from server.schemas.comment import CommentCreate, CommentOut
from server.services.activity import record

router = APIRouter()


def _task_and_membership(db: Session, task_id: int, user_id: int):
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tarea no encontrada")
    membership = db.query(ProjectMember).filter(
        ProjectMember.project_id == task.project_id,
        ProjectMember.user_id == user_id
    ).first()
    if not membership:
        # 404 y no 403: no se revela que la tarea existe
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tarea no encontrada")
    return task, membership


@router.get("/tasks/{task_id}/comments", response_model=list[CommentOut])
def list_comments(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    _task_and_membership(db, task_id, current_user.id)
    return (
        db.query(Comment)
        .options(joinedload(Comment.user))
        .filter(Comment.task_id == task_id)
        .order_by(Comment.id)
        .all()
    )


@router.post("/tasks/{task_id}/comments", response_model=CommentOut, status_code=201)
def create_comment(
    task_id: int,
    data: CommentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    task, _ = _task_and_membership(db, task_id, current_user.id)
    comment = Comment(task_id=task_id, user_id=current_user.id, body=data.body)
    db.add(comment)
    record(db, task.project_id, current_user, "comment",
           f"{current_user.username} comentó en «{task.title}»",
           task_id=task.id, notify=[task.assignee_id, task.created_by])
    db.commit()
    db.refresh(comment)
    return comment


@router.delete("/comments/{comment_id}", status_code=204)
def delete_comment(
    comment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    comment = db.query(Comment).filter(Comment.id == comment_id).first()
    if not comment:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Comentario no encontrado")
    _, membership = _task_and_membership(db, comment.task_id, current_user.id)

    if comment.user_id != current_user.id and membership.role != "owner":
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Solo podés borrar tus comentarios (o ser el creador del proyecto)"
        )
    db.delete(comment)
    db.commit()
