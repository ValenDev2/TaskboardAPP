# Reglas de negocio del tablero:
#   owner  - crea y elimina tareas, las mueve a cualquier estado
#   member - ve todo; solo mueve a "in_progress" o "in_review";
#            no toca tareas que ya estan en "done"

from tests.conftest import register


def move(client, headers, task_id, status):
    return client.patch(f"/api/tasks/{task_id}/status", json={"status": status}, headers=headers)


def test_owner_puede_crear_tareas_y_member_no(client, owner, member, project):
    body = {"title": "Nueva"}
    assert client.post(f"/api/projects/{project}/tasks", json=body, headers=owner).status_code == 201
    assert client.post(f"/api/projects/{project}/tasks", json=body, headers=member).status_code == 403


def test_estado_invalido_es_rechazado(client, owner, project):
    res = client.post(f"/api/projects/{project}/tasks",
                      json={"title": "x", "status": "inventado"}, headers=owner)
    assert res.status_code == 422


def test_member_ve_las_tareas_del_proyecto(client, member, project, task):
    res = client.get(f"/api/projects/{project}/tasks", headers=member)
    assert res.status_code == 200
    assert [t["id"] for t in res.json()] == [task]


def test_member_puede_tomar_y_mandar_a_revision(client, member, task):
    assert move(client, member, task, "in_progress").status_code == 200
    assert move(client, member, task, "in_review").status_code == 200


def test_member_no_puede_marcar_done_ni_volver_a_backlog(client, member, task):
    assert move(client, member, task, "done").status_code == 403
    assert move(client, member, task, "backlog").status_code == 403


def test_member_no_puede_mover_una_tarea_que_esta_en_done(client, owner, member, task):
    assert move(client, owner, task, "done").status_code == 200
    assert move(client, member, task, "in_progress").status_code == 403
    assert move(client, member, task, "in_review").status_code == 403


def test_owner_puede_mover_a_cualquier_estado(client, owner, task):
    for status in ("in_progress", "in_review", "done", "backlog"):
        assert move(client, owner, task, status).status_code == 200


def test_solo_el_owner_elimina_tareas(client, owner, member, task):
    assert client.delete(f"/api/tasks/{task}", headers=member).status_code == 403
    assert client.delete(f"/api/tasks/{task}", headers=owner).status_code == 204


def test_quien_no_es_miembro_no_ve_el_proyecto(client, project):
    extrano = register(client, "extrano")
    assert client.get(f"/api/projects/{project}", headers=extrano).status_code == 404
    assert client.get(f"/api/projects/{project}/tasks", headers=extrano).status_code == 404


def test_solo_el_owner_puede_invitar(client, member, project):
    assert client.post(f"/api/projects/{project}/invite", headers=member).status_code == 403


def test_la_invitacion_se_usa_una_sola_vez(client, owner, project):
    code = client.post(f"/api/projects/{project}/invite", headers=owner).json()["code"]
    primero = register(client, "primero")
    segundo = register(client, "segundo")
    assert client.post("/api/projects/join", json={"code": code}, headers=primero).status_code == 200
    assert client.post("/api/projects/join", json={"code": code}, headers=segundo).status_code == 404
