// Cerrar modales: boton X, clic fuera de la caja y tecla Escape.

describe("Cerrar modales", () => {
  let owner;
  let projectId;

  beforeEach(() => {
    cy.apiRegister("owner").then((u) => {
      owner = u;
    });
    cy.then(() => cy.apiCreateProject(owner.token, "Proyecto modales")).then((id) => {
      projectId = id;
    });
    cy.then(() => cy.apiCreateTask(owner.token, projectId, "Tarea modal"));
    cy.then(() => cy.visitAs(owner.token, `/board.html?project=${projectId}`));
    cy.contains(".task-card", "Tarea modal").click();
    cy.get("#task-modal").should("not.have.class", "hidden");
  });

  it("se cierra con la X", () => {
    cy.get("#task-modal .modal-x").click();
    cy.get("#task-modal").should("have.class", "hidden");
  });

  it("se cierra con Escape", () => {
    cy.get("body").type("{esc}");
    cy.get("#task-modal").should("have.class", "hidden");
  });

  it("se cierra al hacer clic en el fondo, pero no dentro de la caja", () => {
    cy.get("#task-modal .modal-box").click("center");
    cy.get("#task-modal").should("not.have.class", "hidden");
    cy.get("#task-modal").click("topLeft");
    cy.get("#task-modal").should("have.class", "hidden");
  });
});
