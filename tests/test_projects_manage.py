# Editar y borrar proyectos (solo el owner).

from tests.conftest import register


def test_el_owner_edita_nombre_y_descripcion(client, owner, project):
    res = client.patch(f"/api/projects/{project}", headers=owner,
                       json={"name": "Nuevo nombre", "description": "Detalle"})
    assert res.status_code == 200
    body = res.json()
    assert (body["name"], body["description"], body["my_role"]) == ("Nuevo nombre", "Detalle", "owner")


def test_editar_un_solo_campo_no_borra_el_otro(client, owner, project):
    client.patch(f"/api/projects/{project}", headers=owner, json={"description": "D"})
    res = client.patch(f"/api/projects/{project}", headers=owner, json={"name": "Solo nombre"})
    assert res.json()["description"] == "D"


def test_mandar_description_null_la_borra(client, owner, project):
    client.patch(f"/api/projects/{project}", headers=owner, json={"description": "D"})
    res = client.patch(f"/api/projects/{project}", headers=owner, json={"description": None})
    assert res.json()["description"] is None


def test_nombre_vacio_o_nulo_es_rechazado(client, owner, project):
    for body in ({"name": "  "}, {"name": None}):
        assert client.patch(f"/api/projects/{project}", headers=owner, json=body).status_code == 422


def test_el_member_no_puede_editar_ni_borrar(client, member, project):
    assert client.patch(f"/api/projects/{project}", headers=member, json={"name": "X"}).status_code == 403
    assert client.delete(f"/api/projects/{project}", headers=member).status_code == 403


def test_un_ajeno_no_puede_editar_ni_borrar(client, project):
    ajeno = register(client, "ajeno")
    assert client.patch(f"/api/projects/{project}", headers=ajeno, json={"name": "X"}).status_code == 404
    assert client.delete(f"/api/projects/{project}", headers=ajeno).status_code == 404


def test_borrar_el_proyecto_borra_todo_lo_suyo(client, owner, member, project, task):
    client.post(f"/api/tasks/{task}/comments", json={"body": "hola"}, headers=member)
    client.post(f"/api/projects/{project}/invite", headers=owner)

    assert client.delete(f"/api/projects/{project}", headers=owner).status_code == 204

    assert client.get(f"/api/projects/{project}", headers=owner).status_code == 404
    assert client.get(f"/api/projects/{project}/tasks", headers=member).status_code == 404
    assert client.get("/api/projects", headers=owner).json() == []
    assert client.get("/api/projects", headers=member).json() == []


def test_borrar_un_proyecto_no_toca_a_los_demas(client, owner, member, project):
    otro = client.post("/api/projects", json={"name": "Otro"}, headers=owner).json()["id"]
    client.post(f"/api/projects/{otro}/tasks", json={"title": "Sigue aca"}, headers=owner)

    client.delete(f"/api/projects/{project}", headers=owner)

    tareas = client.get(f"/api/projects/{otro}/tasks", headers=owner).json()
    assert [t["title"] for t in tareas] == ["Sigue aca"]
