# routers/tasks.py - Endpoints de tareas
#
# Permisos:
#   Owner  - crear, editar y eliminar tareas, asignarlas a cualquier miembro y
#            moverlas a cualquier estado
#   Member - mover tareas que NO esten en "done", solo hacia "in_progress" o
#            "in_review", y "tomar" una tarea sin responsable (o soltar la propia)

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload, selectinload

from server.database import get_db
from server.models.user import User
from server.models.task import Task
from server.models.member import ProjectMember
from server.services.activity import record, status_label
from server.schemas.task import TaskAssign, TaskCreate, TaskOut, TaskUpdate, TaskUpdateStatus
from server.auth import get_current_user

router = APIRouter()

MEMBER_ALLOWED_STATUSES = {"in_progress", "in_review"}


def _get_membership_or_404(db: Session, project_id: int, user_id: int) -> ProjectMember:
    membership = db.query(ProjectMember).filter(
        ProjectMember.project_id == project_id,
        ProjectMember.user_id == user_id
    ).first()
    if not membership:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Proyecto no encontrado")
    return membership


@router.post("/projects/{project_id}/tasks", response_model=TaskOut, status_code=201)
def create_task(
    project_id: int,
    data: TaskCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    membership = _get_membership_or_404(db, project_id, current_user.id)
    if membership.role != "owner":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Solo el creador puede agregar tareas")

    task = Task(
        project_id=project_id,
        created_by=current_user.id,
        title=data.title,
        description=data.description,
        status=data.status,
        due_date=data.due_date
    )
    db.add(task)
    db.flush()  # para conocer task.id antes de anotar el evento
    record(db, project_id, current_user, "task_created",
           f"{current_user.username} creó «{task.title}»", task_id=task.id)
    db.commit()
    db.refresh(task)
    return task


@router.get("/projects/{project_id}/tasks", response_model=list[TaskOut])
def list_tasks(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    _get_membership_or_404(db, project_id, current_user.id)
    return (
        db.query(Task)
        .options(joinedload(Task.assignee), selectinload(Task.comments))
        .filter(Task.project_id == project_id)
        .order_by(Task.id)
        .all()
    )


@router.patch("/tasks/{task_id}/status", response_model=TaskOut)
def update_task_status(
    task_id: int,
    data: TaskUpdateStatus,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tarea no encontrada")

    membership = _get_membership_or_404(db, task.project_id, current_user.id)

    if membership.role != "owner":
        # Un member no puede tocar una tarea ya completada
        if task.status == "done":
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "No podés mover una tarea que ya fue completada"
            )
        # Y solo puede mover a in_progress o in_review
        if data.status not in MEMBER_ALLOWED_STATUSES:
            raise HTTPException(
                status.HTTP_403_FORBIDDEN,
                "Solo podés mover tareas a 'En curso' o 'En revision'"
            )

    if task.status != data.status:
        record(db, task.project_id, current_user, "task_moved",
               f"{current_user.username} movió «{task.title}» a {status_label(data.status)}",
               task_id=task.id, notify=[task.assignee_id, task.created_by])
    task.status = data.status
    db.commit()
    db.refresh(task)
    return task


def _get_task_or_404(db: Session, task_id: int) -> Task:
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tarea no encontrada")
    return task


@router.patch("/tasks/{task_id}", response_model=TaskOut)
def update_task(
    task_id: int,
    data: TaskUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Edita título, descripción o fecha límite. Solo el creador del proyecto."""
    task = _get_task_or_404(db, task_id)
    membership = _get_membership_or_404(db, task.project_id, current_user.id)
    if membership.role != "owner":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Solo el creador puede editar tareas")

    # model_fields_set distingue "no mandado" de "mandado como null"
    for field in data.model_fields_set:
        setattr(task, field, getattr(data, field))
    db.commit()
    db.refresh(task)
    return task


@router.patch("/tasks/{task_id}/assignee", response_model=TaskOut)
def assign_task(
    task_id: int,
    data: TaskAssign,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Asigna la tarea.

    Owner: la asigna, reasigna o libera, siempre a un miembro del proyecto.
    Member: solo puede "tomar" una tarea sin responsable o soltar la que ya tiene
            asignada; despues el owner decide si el trabajo esta bien.
    """
    task = _get_task_or_404(db, task_id)
    membership = _get_membership_or_404(db, task.project_id, current_user.id)

    if membership.role == "owner":
        if data.user_id is not None:
            _get_membership_or_404_for_assignee(db, task.project_id, data.user_id)
    else:
        if task.status == "done":
            raise HTTPException(
                status.HTTP_403_FORBIDDEN, "No podés cambiar el responsable de una tarea completada"
            )
        toma_una_libre = data.user_id == current_user.id and task.assignee_id in (None, current_user.id)
        suelta_la_suya = data.user_id is None and task.assignee_id == current_user.id
        if not (toma_una_libre or suelta_la_suya):
            if data.user_id == current_user.id:
                raise HTTPException(status.HTTP_403_FORBIDDEN, "La tarea ya tiene responsable")
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Solo el creador puede reasignar tareas")

    anterior = task.assignee_id
    if data.user_id != anterior:
        _record_assignment(db, task, current_user, anterior, data.user_id)
    task.assignee_id = data.user_id
    db.commit()
    db.refresh(task)
    return task


def _record_assignment(db: Session, task: Task, actor: User, anterior, nuevo) -> None:
    """Anota el cambio de responsable y avisa a quien corresponda."""
    nombre = actor.username
    if nuevo is None and anterior == actor.id:
        text, notify = f"{nombre} soltó «{task.title}»", [task.created_by]
    elif nuevo is None:
        text, notify = f"{nombre} dejó sin responsable «{task.title}»", [anterior]
    elif nuevo == actor.id:
        text, notify = f"{nombre} tomó «{task.title}»", [task.created_by]
    else:
        asignado = db.query(User).filter(User.id == nuevo).first()
        text = f"{nombre} asignó «{task.title}» a {asignado.username}"
        notify = [nuevo, anterior]
    record(db, task.project_id, actor, "task_assigned", text, task_id=task.id, notify=notify)


def _get_membership_or_404_for_assignee(db: Session, project_id: int, user_id: int) -> None:
    exists = db.query(ProjectMember).filter(
        ProjectMember.project_id == project_id,
        ProjectMember.user_id == user_id
    ).first()
    if not exists:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Esa persona no es miembro del proyecto")


@router.delete("/tasks/{task_id}", status_code=204)
def delete_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Tarea no encontrada")

    membership = _get_membership_or_404(db, task.project_id, current_user.id)
    if membership.role != "owner":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Solo el creador puede eliminar tareas")

    record(db, task.project_id, current_user, "task_deleted",
           f"{current_user.username} eliminó «{task.title}»",
           task_id=task.id, notify=[task.assignee_id, task.created_by])
    db.delete(task)
    db.commit()
