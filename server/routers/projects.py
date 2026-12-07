# routers/projects.py - Endpoints de proyectos
#
# POST   /projects              → crear un proyecto (el creador queda como owner)
# GET    /projects               → listar mis proyectos (donde soy owner o member)
# GET    /projects/{id}          → ver un proyecto específico
# POST   /projects/{id}/invite   → generar código de invitación (solo owner)
# PATCH  /projects/{id}          → editar nombre/descripción (solo owner)
# DELETE /projects/{id}          → borrar el proyecto y todo lo suyo (solo owner)
# POST   /projects/join          → unirse a un proyecto con un código
# GET    /projects/{id}/members  → listar el equipo
# DELETE /projects/{id}/members/{user_id} → sacar a alguien del proyecto (solo owner)

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from server.database import get_db
from server.models.user import User
from server.models.project import Project
from server.models.member import ProjectMember
from server.models.invitation import Invitation
from server.models.task import Task
from server.schemas.project import (
    ProjectCreate, ProjectOut, ProjectUpdate, InvitationOut, JoinProjectRequest, MemberOut
)
from server.auth import get_current_user
from server.services.activity import record

router = APIRouter()


def _get_membership_or_404(db: Session, project_id: int, user_id: int) -> ProjectMember:
    """
    Helper interno: busca la membresía del usuario en el proyecto.
    Si no existe, el usuario no tiene acceso → error 404.
    Usamos 404 en vez de 403 para no revelar si el proyecto existe.
    """
    membership = db.query(ProjectMember).filter(
        ProjectMember.project_id == project_id,
        ProjectMember.user_id == user_id
    ).first()
    if not membership:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Proyecto no encontrado")
    return membership


@router.post("", response_model=ProjectOut, status_code=201)
def create_project(
    data: ProjectCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Crea un proyecto nuevo. El creador queda automáticamente como owner."""

    project = Project(
        name=data.name,
        description=data.description,
        owner_id=current_user.id
    )
    db.add(project)
    db.commit()
    db.refresh(project)

    # El creador se agrega a sí mismo como miembro con rol "owner"
    membership = ProjectMember(
        project_id=project.id,
        user_id=current_user.id,
        role="owner"
    )
    db.add(membership)
    db.commit()

    result = ProjectOut.model_validate(project)
    result.my_role = "owner"
    return result


@router.get("", response_model=list[ProjectOut])
def list_my_projects(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Lista todos los proyectos donde el usuario es owner o member."""

    memberships = db.query(ProjectMember).filter(
        ProjectMember.user_id == current_user.id
    ).all()

    results = []
    for m in memberships:
        out = ProjectOut.model_validate(m.project)
        out.my_role = m.role
        results.append(out)
    return results


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Devuelve los datos de un proyecto si el usuario tiene acceso."""

    membership = _get_membership_or_404(db, project_id, current_user.id)
    out = ProjectOut.model_validate(membership.project)
    out.my_role = membership.role
    return out


@router.post("/{project_id}/invite", response_model=InvitationOut, status_code=201)
def create_invitation(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Genera un código de invitación. Solo el owner puede invitar."""

    membership = _get_membership_or_404(db, project_id, current_user.id)
    if membership.role != "owner":
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "Solo el creador del proyecto puede invitar usuarios"
        )

    invitation = Invitation(project_id=project_id)
    db.add(invitation)
    db.commit()
    db.refresh(invitation)
    return invitation


@router.post("/join", response_model=ProjectOut)
def join_project(
    data: JoinProjectRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Une al usuario actual a un proyecto usando un código de invitación."""

    invitation = db.query(Invitation).filter(
        Invitation.code == data.code,
        Invitation.status == "pending"
    ).first()

    if not invitation:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "Código de invitación inválido o ya usado"
        )

    # Verificar que no sea ya miembro
    existing = db.query(ProjectMember).filter(
        ProjectMember.project_id == invitation.project_id,
        ProjectMember.user_id == current_user.id
    ).first()
    if existing:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            "Ya sos miembro de este proyecto"
        )

    # Crear la membresía como "member" (no owner)
    membership = ProjectMember(
        project_id=invitation.project_id,
        user_id=current_user.id,
        role="member"
    )
    db.add(membership)

    # Marcar la invitación como usada
    invitation.status = "accepted"
    record(db, invitation.project_id, current_user, "member_joined",
           f"{current_user.username} se unió al proyecto",
           notify=[invitation.project.owner_id])
    db.commit()

    out = ProjectOut.model_validate(membership.project)
    out.my_role = "member"
    return out


@router.get("/{project_id}/members", response_model=list[MemberOut])
def list_members(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Lista a las personas del proyecto. Cualquier miembro puede verla."""
    _get_membership_or_404(db, project_id, current_user.id)
    rows = (
        db.query(ProjectMember, User)
        .join(User, User.id == ProjectMember.user_id)
        .filter(ProjectMember.project_id == project_id)
        .order_by(ProjectMember.id)
        .all()
    )
    return [
        MemberOut(user_id=u.id, username=u.username, role=m.role, joined_at=m.joined_at)
        for m, u in rows
    ]


@router.delete("/{project_id}/members/{user_id}", status_code=204)
def remove_member(
    project_id: int,
    user_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """El owner saca a un miembro. Sus tareas quedan sin responsable."""
    membership = _get_membership_or_404(db, project_id, current_user.id)
    if membership.role != "owner":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Solo el creador puede quitar miembros")

    target = db.query(ProjectMember).filter(
        ProjectMember.project_id == project_id,
        ProjectMember.user_id == user_id
    ).first()
    if not target:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Esa persona no es miembro del proyecto")
    if target.role == "owner":
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "No se puede quitar al creador del proyecto")

    db.query(Task).filter(
        Task.project_id == project_id, Task.assignee_id == user_id
    ).update({Task.assignee_id: None})
    quitado = db.query(User).filter(User.id == user_id).first()
    project = db.query(Project).filter(Project.id == project_id).first()
    record(db, project_id, current_user, "member_removed",
           f"{current_user.username} quitó a {quitado.username} del proyecto",
           notify=[user_id],
           notify_text=f"{current_user.username} te quitó del proyecto «{project.name}»")
    db.delete(target)
    db.commit()


@router.patch("/{project_id}", response_model=ProjectOut)
def update_project(
    project_id: int,
    data: ProjectUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Edita nombre y/o descripción. Solo el owner."""
    membership = _get_membership_or_404(db, project_id, current_user.id)
    if membership.role != "owner":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Solo el creador puede editar el proyecto")

    project = db.query(Project).filter(Project.id == project_id).first()
    for field in data.model_fields_set:
        setattr(project, field, getattr(data, field))
    db.commit()
    db.refresh(project)

    out = ProjectOut.model_validate(project)
    out.my_role = membership.role
    return out


@router.delete("/{project_id}", status_code=204)
def delete_project(
    project_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Borra el proyecto con sus tareas, comentarios, miembros e invitaciones. Solo el owner."""
    membership = _get_membership_or_404(db, project_id, current_user.id)
    if membership.role != "owner":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Solo el creador puede borrar el proyecto")

    project = db.query(Project).filter(Project.id == project_id).first()
    db.delete(project)  # las cascadas del modelo borran todo lo que cuelga de el
    db.commit()
