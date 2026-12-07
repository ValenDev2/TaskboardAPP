# Feed de actividad y notificaciones: quien recibe aviso y quien no.

from server.database import SessionLocal
from server.models.activity import Activity
from server.models.notification import Notification
from tests.conftest import register


def avisos(client, headers):
    return client.get("/api/notifications", headers=headers).json()


def textos(client, headers):
    return [n["text"] for n in avisos(client, headers)["items"]]


def feed(client, headers, project):
    return client.get(f"/api/projects/{project}/activity", headers=headers).json()


def miembro_id(client, owner, project, username):
    miembros = client.get(f"/api/projects/{project}/members", headers=owner).json()
    return next(m["user_id"] for m in miembros if m["username"] == username)


# -- Feed --

def test_crear_tarea_queda_en_el_feed_para_todo_el_equipo(client, owner, member, project, task):
    eventos = feed(client, member, project)
    assert eventos[0]["text"] == "duenio creó «Tarea de prueba»"
    assert eventos[0]["actor_username"] == "duenio" and eventos[0]["type"] == "task_created"


def test_el_feed_sale_del_mas_nuevo_al_mas_viejo(client, owner, project, task):
    client.patch(f"/api/tasks/{task}/status", json={"status": "done"}, headers=owner)
    tipos = [e["type"] for e in feed(client, owner, project)]
    assert tipos[:3] == ["task_moved", "task_created", "member_joined"]


def test_un_ajeno_no_ve_el_feed(client, project):
    ajeno = register(client, "ajeno")
    assert client.get(f"/api/projects/{project}/activity", headers=ajeno).status_code == 404


def test_mover_a_la_misma_columna_no_anota_nada(client, owner, project, task):
    antes = len(feed(client, owner, project))
    client.patch(f"/api/tasks/{task}/status", json={"status": "backlog"}, headers=owner)
    assert len(feed(client, owner, project)) == antes


# -- Quien recibe aviso --

def test_unirse_avisa_al_creador(client, owner, member, project):
    assert textos(client, owner) == ["miembro se unió al proyecto"]
    assert avisos(client, member)["unread_count"] == 0


def test_mover_una_tarea_avisa_al_creador_y_no_a_quien_la_movio(client, owner, member, project, task):
    client.patch(f"/api/tasks/{task}/status", json={"status": "in_review"}, headers=member)
    assert "miembro movió «Tarea de prueba» a En revisión" in textos(client, owner)
    assert textos(client, member) == []


def test_asignar_avisa_al_responsable(client, owner, member, project, task):
    mid = miembro_id(client, owner, project, "miembro")
    client.patch(f"/api/tasks/{task}/assignee", json={"user_id": mid}, headers=owner)
    assert textos(client, member) == ["duenio asignó «Tarea de prueba» a miembro"]


def test_tomar_una_tarea_avisa_al_creador(client, owner, member, project, task):
    mid = miembro_id(client, owner, project, "miembro")
    client.patch(f"/api/tasks/{task}/assignee", json={"user_id": mid}, headers=member)
    assert "miembro tomó «Tarea de prueba»" in textos(client, owner)
    assert textos(client, member) == []


def test_soltar_y_liberar_avisan_a_quien_corresponde(client, owner, member, project, task):
    mid = miembro_id(client, owner, project, "miembro")
    client.patch(f"/api/tasks/{task}/assignee", json={"user_id": mid}, headers=owner)
    client.patch(f"/api/tasks/{task}/assignee", json={"user_id": None}, headers=owner)
    assert textos(client, member)[0] == "duenio dejó sin responsable «Tarea de prueba»"

    client.patch(f"/api/tasks/{task}/assignee", json={"user_id": mid}, headers=member)
    client.patch(f"/api/tasks/{task}/assignee", json={"user_id": None}, headers=member)
    assert "miembro soltó «Tarea de prueba»" in textos(client, owner)


def test_reasignar_avisa_al_nuevo_y_al_anterior(client, owner, member, project, task):
    otro = register(client, "tercero")
    code = client.post(f"/api/projects/{project}/invite", headers=owner).json()["code"]
    client.post("/api/projects/join", json={"code": code}, headers=otro)
    mid = miembro_id(client, owner, project, "miembro")
    tid = miembro_id(client, owner, project, "tercero")
    client.patch(f"/api/tasks/{task}/assignee", json={"user_id": mid}, headers=owner)
    client.patch(f"/api/tasks/{task}/assignee", json={"user_id": tid}, headers=owner)
    assert textos(client, otro) == ["duenio asignó «Tarea de prueba» a tercero"]
    assert textos(client, member)[0] == "duenio asignó «Tarea de prueba» a tercero"


def test_comentar_avisa_al_responsable_y_al_creador_sin_duplicar(client, owner, member, project, task):
    mid = miembro_id(client, owner, project, "miembro")
    client.patch(f"/api/tasks/{task}/assignee", json={"user_id": mid}, headers=owner)
    antes_miembro = len(textos(client, member))

    client.post(f"/api/tasks/{task}/comments", json={"body": "hola"}, headers=owner)
    assert len(textos(client, member)) == antes_miembro + 1  # el responsable
    assert "duenio comentó en «Tarea de prueba»" in textos(client, member)

    client.post(f"/api/tasks/{task}/comments", json={"body": "respondo"}, headers=member)
    # el creador recibe un solo aviso por comentario
    assert textos(client, owner).count("miembro comentó en «Tarea de prueba»") == 1


def test_comentar_en_tu_propia_tarea_no_te_avisa(client, owner, project, task):
    client.post(f"/api/tasks/{task}/comments", json={"body": "nota"}, headers=owner)
    assert textos(client, owner) == ["miembro se unió al proyecto"]


def test_eliminar_una_tarea_avisa_al_responsable_y_el_feed_la_recuerda(client, owner, member, project, task):
    mid = miembro_id(client, owner, project, "miembro")
    client.patch(f"/api/tasks/{task}/assignee", json={"user_id": mid}, headers=owner)
    client.delete(f"/api/tasks/{task}", headers=owner)
    assert textos(client, member)[0] == "duenio eliminó «Tarea de prueba»"
    assert feed(client, owner, project)[0]["type"] == "task_deleted"


def test_quitar_a_un_miembro_le_avisa(client, owner, member, project):
    mid = miembro_id(client, owner, project, "miembro")
    client.delete(f"/api/projects/{project}/members/{mid}", headers=owner)
    aviso = avisos(client, member)["items"][0]
    assert aviso["text"] == "duenio te quitó del proyecto «Proyecto de prueba»"
    assert aviso["type"] == "member_removed"
    assert feed(client, owner, project)[0]["text"] == "duenio quitó a miembro del proyecto"


# -- Leer avisos --

def test_contador_y_marcar_como_leidos(client, owner, member, project, task):
    client.patch(f"/api/tasks/{task}/status", json={"status": "in_progress"}, headers=member)
    client.post(f"/api/tasks/{task}/comments", json={"body": "x"}, headers=member)
    datos = avisos(client, owner)
    assert datos["unread_count"] == 3  # unirse, mover, comentar
    assert [n["read"] for n in datos["items"]] == [False, False, False]

    primero = datos["items"][0]["id"]
    assert client.post(f"/api/notifications/{primero}/read", headers=owner).status_code == 204
    assert avisos(client, owner)["unread_count"] == 2

    assert client.post("/api/notifications/read-all", headers=owner).status_code == 204
    assert avisos(client, owner)["unread_count"] == 0
    assert len(avisos(client, owner)["items"]) == 3  # siguen en la lista


def test_el_aviso_trae_proyecto_y_tarea_para_abrirlo(client, owner, member, project, task):
    client.patch(f"/api/tasks/{task}/status", json={"status": "in_progress"}, headers=member)
    n = avisos(client, owner)["items"][0]
    assert n["project_id"] == project and n["task_id"] == task
    assert n["project_name"] == "Proyecto de prueba"


def test_no_se_puede_marcar_el_aviso_de_otro(client, owner, member, project, task):
    client.patch(f"/api/tasks/{task}/status", json={"status": "in_progress"}, headers=member)
    aviso_del_owner = avisos(client, owner)["items"][0]["id"]
    assert client.post(f"/api/notifications/{aviso_del_owner}/read", headers=member).status_code == 404
    assert client.post("/api/notifications/9999/read", headers=owner).status_code == 404
    assert avisos(client, owner)["unread_count"] == 2


def test_read_all_no_toca_los_avisos_de_otros(client, owner, member, project, task):
    client.patch(f"/api/tasks/{task}/status", json={"status": "in_progress"}, headers=member)
    client.post("/api/notifications/read-all", headers=member)
    assert avisos(client, owner)["unread_count"] == 2


def test_sin_sesion_no_hay_avisos(client):
    assert client.get("/api/notifications").status_code in (401, 403)


# -- Borrados --

def test_borrar_el_proyecto_borra_su_actividad_y_avisos(client, owner, member, project, task):
    client.patch(f"/api/tasks/{task}/status", json={"status": "in_progress"}, headers=member)
    client.delete(f"/api/projects/{project}", headers=owner)
    with SessionLocal() as db:
        assert db.query(Activity).count() == 0
        assert db.query(Notification).count() == 0
