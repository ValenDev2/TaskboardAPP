# Comentarios en tareas: cualquier miembro comenta; borra el autor o el owner.

from tests.conftest import register


def comentar(client, headers, task, body="Listo para revisar"):
    return client.post(f"/api/tasks/{task}/comments", json={"body": body}, headers=headers)


def test_un_miembro_comenta_y_todos_lo_ven(client, owner, member, task):
    res = comentar(client, member, task, "Ya lo empece")
    assert res.status_code == 201
    assert res.json()["username"] == "miembro" and res.json()["body"] == "Ya lo empece"

    vistos_por_owner = client.get(f"/api/tasks/{task}/comments", headers=owner).json()
    assert [c["body"] for c in vistos_por_owner] == ["Ya lo empece"]


def test_los_comentarios_salen_en_orden(client, owner, member, task):
    comentar(client, owner, task, "primero")
    comentar(client, member, task, "segundo")
    cuerpos = [c["body"] for c in client.get(f"/api/tasks/{task}/comments", headers=owner).json()]
    assert cuerpos == ["primero", "segundo"]


def test_comentario_vacio_o_demasiado_largo_es_rechazado(client, owner, task):
    for body in ("", "   ", "x" * 1001):
        assert comentar(client, owner, task, body).status_code == 422


def test_un_ajeno_no_puede_leer_ni_comentar(client, task):
    ajeno = register(client, "ajeno")
    assert client.get(f"/api/tasks/{task}/comments", headers=ajeno).status_code == 404
    assert comentar(client, ajeno, task).status_code == 404


def test_comentar_en_una_tarea_inexistente(client, owner):
    assert comentar(client, owner, 9999).status_code == 404


def test_el_autor_borra_su_comentario(client, owner, member, task):
    cid = comentar(client, member, task).json()["id"]
    assert client.delete(f"/api/comments/{cid}", headers=member).status_code == 204
    assert client.get(f"/api/tasks/{task}/comments", headers=owner).json() == []


def test_el_owner_borra_el_comentario_de_otro(client, owner, member, task):
    cid = comentar(client, member, task).json()["id"]
    assert client.delete(f"/api/comments/{cid}", headers=owner).status_code == 204


def test_un_miembro_no_borra_el_comentario_de_otro(client, owner, member, task):
    cid = comentar(client, owner, task).json()["id"]
    assert client.delete(f"/api/comments/{cid}", headers=member).status_code == 403


def test_la_tarea_informa_su_cantidad_de_comentarios(client, owner, member, project, task):
    comentar(client, owner, task)
    comentar(client, member, task)
    tareas = client.get(f"/api/projects/{project}/tasks", headers=member).json()
    assert tareas[0]["comments_count"] == 2


def test_borrar_la_tarea_borra_sus_comentarios(client, owner, member, project, task):
    cid = comentar(client, member, task).json()["id"]
    assert client.delete(f"/api/tasks/{task}", headers=owner).status_code == 204
    assert client.delete(f"/api/comments/{cid}", headers=owner).status_code == 404
