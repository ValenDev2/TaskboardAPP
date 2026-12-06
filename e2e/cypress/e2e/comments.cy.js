// Comentarios en tareas: todos los miembros comentan; borra el autor o el creador.

describe("Comentarios", () => {
  let owner;
  let member;
  let projectId;
  let task;

  beforeEach(() => {
    cy.apiRegister("owner").then((u) => {
      owner = u;
    });
    cy.apiRegister("member").then((u) => {
      member = u;
    });
    cy.then(() => cy.apiCreateProject(owner.token, "Proyecto con charla")).then((id) => {
      projectId = id;
    });
    cy.then(() => cy.apiCreateTask(owner.token, projectId, "Revisar el README")).then((t) => {
      task = t;
    });
    cy.then(() => cy.apiInvite(owner.token, projectId)).then((code) => {
      cy.apiJoin(member.token, code);
    });
  });

  it("un miembro comenta una tarea y el comentario queda guardado", () => {
    cy.visitAs(member.token, `/board.html?project=${projectId}`);
    cy.contains(".task-card", "Revisar el README").click();
    cy.get("#comments-list").should("contain", "Todavía no hay comentarios");

    cy.get("#comment-input").type("Ya lo empece, falta la parte de Docker");
    cy.get("#comment-send").click();

    cy.get(".comment").should("have.length", 1).and("contain", member.username).and("contain", "falta la parte de Docker");
    cy.get("#comment-input").should("have.value", "");

    cy.reload();
    cy.contains(".task-card", "Revisar el README").click();
    cy.get(".comment").should("have.length", 1);
  });

  it("la tarjeta muestra la cantidad de comentarios", () => {
    cy.apiComment(owner.token, task.id, "Uno");
    cy.apiComment(member.token, task.id, "Dos");
    cy.visitAs(owner.token, `/board.html?project=${projectId}`);

    cy.contains(".task-card", "Revisar el README").should("contain", "2 comentarios");
  });

  it("el contador de la tarjeta se actualiza al comentar y al borrar", () => {
    cy.visitAs(owner.token, `/board.html?project=${projectId}`);
    cy.contains(".task-card", "Revisar el README").should("not.contain", "comentario").click();

    cy.get("#comment-input").type("Primer comentario");
    cy.get("#comment-send").click();
    cy.get(".comment").should("have.length", 1);
    cy.get("#task-modal-close").click();
    cy.contains(".task-card", "Revisar el README").should("contain", "1 comentario");

    cy.contains(".task-card", "Revisar el README").click();
    cy.get(".comment-delete").click();
    cy.get(".comment").should("not.exist");
    cy.get("#task-modal-close").click();
    cy.contains(".task-card", "Revisar el README").should("not.contain", "comentario");
  });

  it("un miembro solo puede borrar sus propios comentarios", () => {
    cy.apiComment(owner.token, task.id, "Comentario del creador");
    cy.apiComment(member.token, task.id, "Comentario del miembro");
    cy.visitAs(member.token, `/board.html?project=${projectId}`);
    cy.contains(".task-card", "Revisar el README").click();

    cy.get(".comment").should("have.length", 2);
    cy.contains(".comment", "Comentario del creador").find(".comment-delete").should("not.exist");
    cy.contains(".comment", "Comentario del miembro").find(".comment-delete").click();
    cy.get(".comment").should("have.length", 1).and("contain", "Comentario del creador");
  });

  it("el creador puede borrar el comentario de cualquiera", () => {
    cy.apiComment(member.token, task.id, "Comentario del miembro");
    cy.visitAs(owner.token, `/board.html?project=${projectId}`);
    cy.contains(".task-card", "Revisar el README").click();

    cy.contains(".comment", "Comentario del miembro").find(".comment-delete").click();
    cy.get(".comment").should("not.exist");
  });

  it("un comentario con HTML se muestra como texto y no se ejecuta", () => {
    cy.apiComment(owner.token, task.id, "<img src=x onerror=\"window.hackeado=true\"> <b>negrita</b>");
    cy.visitAs(owner.token, `/board.html?project=${projectId}`);
    cy.contains(".task-card", "Revisar el README").click();

    cy.get(".comment-body").should("contain", "<b>negrita</b>");
    cy.get(".comment-body img").should("not.exist");
    cy.window().its("hackeado").should("be.undefined");
  });
});
