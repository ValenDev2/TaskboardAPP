describe("Tablero (usuario creador)", () => {
  let owner;

  beforeEach(() => {
    cy.apiRegister("owner").then((user) => {
      owner = user;
    });
  });

  it("crea un proyecto desde el dashboard y abre su tablero", () => {
    cy.visitAs(owner.token, "/dashboard.html");
    cy.contains("button", "+ Nuevo proyecto").click();
    cy.get("#new-project-name").type("La Reserva Game");
    cy.contains("#create-form button", "Crear").click();

    cy.get("#project-list").contains(".project-card", "La Reserva Game").should("contain", "Creador");
    cy.contains(".project-card", "La Reserva Game").click();

    cy.url().should("include", "board.html");
    cy.get("#project-title").should("have.text", "La Reserva Game");
    cy.get(".column").should("have.length", 4);
  });

  it("crea una tarea en Backlog", () => {
    cy.apiCreateProject(owner.token).then((projectId) => {
      cy.visitAs(owner.token, `/board.html?project=${projectId}`);
      cy.contains("button", "+ Nueva tarea").click();
      cy.get("#new-task-title").type("Escribir el README");
      cy.get("#new-task-desc").type("Con capturas");
      cy.contains("#new-task-modal button", "Crear tarea").click();

      cy.get("#col-backlog").should("contain", "Escribir el README").and("contain", "Con capturas");
      cy.get("#count-backlog").should("have.text", "1");
    });
  });

  it("mueve una tarea entre columnas y el cambio persiste al recargar", () => {
    cy.apiCreateProject(owner.token).then((projectId) => {
      cy.apiCreateTask(owner.token, projectId, "Tarea movible");
      cy.visitAs(owner.token, `/board.html?project=${projectId}`);

      cy.dragTaskTo("Tarea movible", "in_progress");
      cy.get("#col-in_progress").should("contain", "Tarea movible");
      cy.get("#count-in_progress").should("have.text", "1");
      cy.get("#count-backlog").should("have.text", "0");

      cy.reload();
      cy.get("#col-in_progress").should("contain", "Tarea movible");

      // El creador puede llevarla hasta Hecho
      cy.dragTaskTo("Tarea movible", "done");
      cy.get("#col-done").should("contain", "Tarea movible");
    });
  });

  it("elimina una tarea", () => {
    cy.apiCreateProject(owner.token).then((projectId) => {
      cy.apiCreateTask(owner.token, projectId, "Tarea a borrar");
      cy.visitAs(owner.token, `/board.html?project=${projectId}`);

      // Cypress acepta el confirm() del navegador por defecto
      cy.contains(".task-card", "Tarea a borrar").find(".task-delete").click();
      cy.get("#col-backlog").should("not.contain", "Tarea a borrar");
      cy.get("#count-backlog").should("have.text", "0");
    });
  });

  it("genera un codigo de invitacion", () => {
    cy.apiCreateProject(owner.token).then((projectId) => {
      cy.visitAs(owner.token, `/board.html?project=${projectId}`);
      cy.get("#invite-btn").click();
      cy.contains("#invite-modal button", "Generar código").click();
      cy.get("#invite-code-box").invoke("text").should("have.length.at.least", 6);
    });
  });
});
