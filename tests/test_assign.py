# Asignacion, edicion, fecha limite y gestion de miembros.
#
#   Owner  asigna a cualquier miembro, edita y quita miembros.
#   Member "toma" una tarea libre o suelta la propia; nunca reasigna ni edita.

from tests.conftest import register


def _me(client, headers):
    return client.get("/api/auth/me", headers=headers).json()["id"]


def assign(client, headers, task, user_id):
    return client.patch(f"/api/tasks/{task}/assignee", json={"user_id": user_id}, headers=headers)


# ── asignar ──────────────────────────────────────────────────────────────

def test_el_owner_asigna_a_un_miembro(client, owner, member, task):
    member_id = _me(client, member)
    res = assign(client, owner, task, member_id)
    assert res.status_code == 200
    assert res.json()["assignee_id"] == member_id
    assert res.json()["assignee_username"] == "miembro"


def test_el_owner_puede_reasignar_y_liberar(client, owner, member, task):
    assign(client, owner, task, _me(client, member))
    owner_id = _me(client, owner)
    assert assign(client, owner, task, owner_id).json()["assignee_id"] == owner_id
    assert assign(client, owner, task, None).json()["assignee_id"] is None


def test_no_se_puede_asignar_a_alguien_ajeno_al_proyecto(client, owner, task):
    ajeno = register(client, "ajeno")
    res = assign(client, owner, task, _me(client, ajeno))
    assert res.status_code == 400


def test_el_member_toma_una_tarea_sin_responsable(client, owner, member, task):
    member_id = _me(client, member)
    res = assign(client, member, task, member_id)
    assert res.status_code == 200 and res.json()["assignee_id"] == member_id


def test_el_member_no_toma_una_tarea_que_ya_tiene_responsable(client, owner, member, task):
    assign(client, owner, task, _me(client, owner))
    res = assign(client, member, task, _me(client, member))
    assert res.status_code == 403


def test_el_member_no_asigna_a_otra_persona(client, owner, member, task):
    res = assign(client, member, task, _me(client, owner))
    assert res.status_code == 403


def test_el_member_suelta_su_tarea_pero_no_la_de_otro(client, owner, member, task):
    member_id = _me(client, member)
    assign(client, member, task, member_id)
    assert assign(client, member, task, None).json()["assignee_id"] is None

    assign(client, owner, task, _me(client, owner))
    assert assign(client, member, task, None).status_code == 403


def test_el_member_no_cambia_el_responsable_de_una_tarea_hecha(client, owner, member, task):
    client.patch(f"/api/tasks/{task}/status", json={"status": "done"}, headers=owner)
    assert assign(client, member, task, _me(client, member)).status_code == 403


def test_un_ajeno_no_puede_asignar(client, task):
    ajeno = register(client, "ajeno")
    assert assign(client, ajeno, task, _me(client, ajeno)).status_code == 404


def test_el_listado_incluye_el_responsable(client, owner, member, project, task):
    assign(client, owner, task, _me(client, member))
    tareas = client.get(f"/api/projects/{project}/tasks", headers=member).json()
    assert tareas[0]["assignee_username"] == "miembro"


# ── editar y fecha limite ────────────────────────────────────────────────

def test_el_owner_edita_titulo_descripcion_y_fecha(client, owner, task):
    res = client.patch(f"/api/tasks/{task}", headers=owner, json={
        "title": "Nuevo titulo", "description": "Detalle", "due_date": "2026-12-31"})
    assert res.status_code == 200
    body = res.json()
    assert (body["title"], body["description"], body["due_date"]) == (
        "Nuevo titulo", "Detalle", "2026-12-31")


def test_editar_solo_un_campo_no_borra_los_demas(client, owner, task):
    client.patch(f"/api/tasks/{task}", headers=owner, json={"description": "D", "due_date": "2026-12-31"})
    res = client.patch(f"/api/tasks/{task}", headers=owner, json={"title": "Solo titulo"})
    assert res.json()["description"] == "D" and res.json()["due_date"] == "2026-12-31"


def test_mandar_null_borra_la_fecha_y_la_descripcion(client, owner, task):
    client.patch(f"/api/tasks/{task}", headers=owner, json={"description": "D", "due_date": "2026-12-31"})
    res = client.patch(f"/api/tasks/{task}", headers=owner, json={"description": None, "due_date": None})
    assert res.json()["description"] is None and res.json()["due_date"] is None


def test_el_member_no_puede_editar(client, member, task):
    res = client.patch(f"/api/tasks/{task}", headers=member, json={"title": "Hackeado"})
    assert res.status_code == 403


def test_titulo_vacio_o_fecha_invalida_son_rechazados(client, owner, task):
    for body in ({"title": "   "}, {"title": None}, {"due_date": "no-es-fecha"}):
        assert client.patch(f"/api/tasks/{task}", headers=owner, json=body).status_code == 422


def test_crear_una_tarea_con_fecha_limite(client, owner, project):
    res = client.post(f"/api/projects/{project}/tasks", headers=owner,
                      json={"title": "Con fecha", "due_date": "2027-01-15"})
    assert res.status_code == 201 and res.json()["due_date"] == "2027-01-15"


# ── miembros ─────────────────────────────────────────────────────────────

def test_cualquier_miembro_ve_el_equipo(client, owner, member, project):
    equipo = client.get(f"/api/projects/{project}/members", headers=member).json()
    assert [(m["username"], m["role"]) for m in equipo] == [("duenio", "owner"), ("miembro", "member")]


def test_un_ajeno_no_ve_el_equipo(client, project):
    ajeno = register(client, "ajeno")
    assert client.get(f"/api/projects/{project}/members", headers=ajeno).status_code == 404


def test_el_owner_saca_a_un_miembro_y_sus_tareas_quedan_libres(client, owner, member, project, task):
    member_id = _me(client, member)
    assign(client, owner, task, member_id)

    res = client.delete(f"/api/projects/{project}/members/{member_id}", headers=owner)
    assert res.status_code == 204

    tareas = client.get(f"/api/projects/{project}/tasks", headers=owner).json()
    assert tareas[0]["assignee_id"] is None
    # y ya no tiene acceso al proyecto
    assert client.get(f"/api/projects/{project}/tasks", headers=member).status_code == 404


def test_el_member_no_puede_sacar_a_nadie(client, owner, member, project):
    res = client.delete(f"/api/projects/{project}/members/{_me(client, owner)}", headers=member)
    assert res.status_code == 403


def test_no_se_puede_quitar_al_owner(client, owner, project):
    res = client.delete(f"/api/projects/{project}/members/{_me(client, owner)}", headers=owner)
    assert res.status_code == 400
