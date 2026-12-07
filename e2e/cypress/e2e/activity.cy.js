// Feed de actividad y campanita de notificaciones.

describe("Actividad y notificaciones", () => {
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
    cy.then(() => cy.apiCreateProject(owner.token, "Proyecto con avisos")).then((id) => {
      projectId = id;
    });
    cy.then(() => cy.apiCreateTask(owner.token, projectId, "Armar el informe")).then((t) => {
      task = t;
    });
    cy.then(() => cy.apiInvite(owner.token, projectId)).then((code) => {
      cy.apiJoin(member.token, code);
    });
  });

  it("la campanita no muestra contador si no hay avisos", () => {
    cy.visitAs(member.token, `/board.html?project=${projectId}`);
    cy.get("#bell-btn").should("be.visible");
    cy.get("#bell-badge").should("have.class", "hidden");
    cy.get("#bell-btn").click();
    cy.get("#bell-panel").should("contain", "Todavía no tenés avisos");
  });

  it("cuando el miembro mueve y comenta una tarea, el creador ve los avisos", () => {
    cy.then(() => cy.apiMoveTask(member.token, task.id, "in_review"));
    cy.then(() => cy.apiComment(member.token, task.id, "Listo para revisar"));

    cy.visitAs(owner.token, `/board.html?project=${projectId}`);
    cy.get("#bell-badge").should("not.have.class", "hidden").and("have.text", "3");
    cy.get("#bell-btn").click();
    cy.get(".notif-item").should("have.length", 3);
    cy.get(".notif-item").first().should("contain", `${member.username} comentó en «Armar el informe»`);
    cy.get(".notif-item").eq(1).should("contain", "a En revisión");
  });

  it("tocar un aviso lo marca como leido y abre la tarea", () => {
    cy.then(() => cy.apiComment(member.token, task.id, "Mirá esto"));

    cy.visitAs(owner.token, "/dashboard.html");
    cy.get("#bell-badge").should("not.have.class", "hidden");
    cy.get("#bell-btn").click();
    cy.get(".notif-item.unread").first().click();

    cy.location("search").should("not.include", "task=");
    cy.get("#task-modal").should("not.have.class", "hidden");
    cy.get("#edit-title").should("have.value", "Armar el informe"); // el creador ve el formulario de edicion
    cy.get(".comment").should("contain", "Mirá esto");

    cy.reload();
    cy.get("#bell-badge").should("contain", "1"); // solo queda el aviso de "se unió"
  });

  it("marcar todo como leido apaga el contador", () => {
    cy.then(() => cy.apiComment(member.token, task.id, "Uno"));
    cy.visitAs(owner.token, `/board.html?project=${projectId}`);
    cy.get("#bell-badge").should("not.have.class", "hidden");
    cy.get("#bell-btn").click();
    cy.get("#bell-readall").click();
    cy.get("#bell-badge").should("have.class", "hidden");
    cy.get(".notif-item.unread").should("not.exist");
    cy.get(".notif-item").should("have.length.at.least", 1);
  });

  it("quien hace la accion no recibe aviso de lo que hizo", () => {
    cy.then(() => cy.apiMoveTask(member.token, task.id, "in_progress"));
    cy.visitAs(member.token, `/board.html?project=${projectId}`);
    cy.get("#bell-badge").should("have.class", "hidden");
  });

  it("la campanita se cierra con Escape", () => {
    cy.visitAs(owner.token, `/board.html?project=${projectId}`);
    cy.get("#bell-btn").click();
    cy.get("#bell-panel").should("be.visible");
    cy.get("body").type("{esc}");
    cy.get("#bell-panel").should("not.be.visible");
  });

  it("el feed de actividad lo ve todo el equipo, del evento mas nuevo al mas viejo", () => {
    cy.then(() => cy.apiMoveTask(member.token, task.id, "in_progress"));
    cy.visitAs(member.token, `/board.html?project=${projectId}`);
    cy.contains(".task-card", "Armar el informe"); // esperar a que cargue el tablero
    cy.get("#activity-btn").click();
    cy.get(".activity-item").should("have.length", 3);
    cy.get(".activity-item").first().should("contain", "a En curso");
    // La tarea se creo antes de que el miembro se uniera: del mas nuevo al mas viejo
    cy.get(".activity-item").eq(1).should("contain", `${member.username} se unió al proyecto`);
    cy.get(".activity-item").last().should("contain", `${owner.username} creó «Armar el informe»`);
    cy.get("#activity-modal .modal-x").click();
    cy.get("#activity-modal").should("have.class", "hidden");
  });
});
