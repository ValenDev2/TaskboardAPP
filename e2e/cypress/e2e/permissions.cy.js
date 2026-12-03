// Reglas de roles, probadas desde el navegador:
//   creador: crea y borra tareas, invita y mueve a cualquier columna
//   miembro: solo mueve a "En curso" o "En revision"; nunca toca una tarea en "Hecho"

describe("Permisos por rol", () => {
  let owner;
  let member;
  let projectId;

  beforeEach(() => {
    cy.apiRegister("owner").then((u) => {
      owner = u;
    });
    cy.apiRegister("member").then((u) => {
      member = u;
    });
    cy.then(() => cy.apiCreateProject(owner.token, "Proyecto compartido")).then((id) => {
      projectId = id;
    });
    cy.then(() => cy.apiCreateTask(owner.token, projectId, "Tarea compartida"));
    cy.then(() => cy.apiInvite(owner.token, projectId)).then((code) => {
      cy.apiJoin(member.token, code);
    });
  });

  it("el miembro se une a un proyecto con un codigo de invitacion", () => {
    cy.apiRegister("nuevo").then((nuevo) => {
      cy.apiInvite(owner.token, projectId).then((code) => {
        cy.visitAs(nuevo.token, "/dashboard.html");
        cy.contains("button", "Unirme con código").click();
        cy.get("#join-code").type(code);
        cy.contains("#join-form button", "Unirme").click();

        cy.contains(".project-card", "Proyecto compartido").should("contain", "Miembro");
      });
    });
  });

  it("el miembro ve las tareas pero no puede crear, borrar ni invitar", () => {
    cy.visitAs(member.token, `/board.html?project=${projectId}`);

    cy.get("#col-backlog").should("contain", "Tarea compartida");
    cy.contains("button", "+ Nueva tarea").should("not.exist");
    cy.get("#invite-btn").should("not.be.visible");
    cy.get(".task-delete").should("not.exist");
  });

  it("el miembro puede pasar la tarea a En curso y a En revision", () => {
    cy.visitAs(member.token, `/board.html?project=${projectId}`);

    cy.dragTaskTo("Tarea compartida", "in_progress");
    cy.get("#col-in_progress").should("contain", "Tarea compartida");

    cy.dragTaskTo("Tarea compartida", "in_review");
    cy.get("#col-in_review").should("contain", "Tarea compartida");
  });

  it("el miembro no puede pasar la tarea a Hecho", () => {
    cy.visitAs(member.token, `/board.html?project=${projectId}`);

    cy.dragTaskTo("Tarea compartida", "done");
    cy.get("#error-box").should("be.visible").and("contain", "Solo podés mover");
    cy.get("#col-backlog").should("contain", "Tarea compartida");
    cy.get("#col-done").should("not.contain", "Tarea compartida");
  });

  it("el miembro no puede sacar una tarea de Hecho", () => {
    // El creador la deja en Hecho
    cy.visitAs(owner.token, `/board.html?project=${projectId}`);
    cy.dragTaskTo("Tarea compartida", "done");
    cy.get("#col-done").should("contain", "Tarea compartida");

    // El miembro intenta reabrirla: el servidor lo rechaza y queda en Hecho
    cy.visitAs(member.token, `/board.html?project=${projectId}`);
    cy.dragTaskTo("Tarea compartida", "in_progress");
    cy.get("#error-box").should("be.visible");
    cy.get("#col-done").should("contain", "Tarea compartida");
    cy.get("#col-in_progress").should("not.contain", "Tarea compartida");
  });
});
