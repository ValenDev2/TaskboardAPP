// Ajustes del proyecto: editar nombre y descripcion, y borrarlo (solo el creador).

describe("Ajustes del proyecto", () => {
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
    cy.then(() => cy.apiCreateProject(owner.token, "Proyecto original")).then((id) => {
      projectId = id;
    });
    cy.then(() => cy.apiCreateTask(owner.token, projectId, "Tarea del proyecto"));
    cy.then(() => cy.apiInvite(owner.token, projectId)).then((code) => {
      cy.apiJoin(member.token, code);
    });
  });

  it("el creador cambia el nombre y la descripcion", () => {
    cy.visitAs(owner.token, `/board.html?project=${projectId}`);
    cy.get("#settings-btn").click();
    cy.get("#project-name-input").should("have.value", "Proyecto original").clear().type("Proyecto renombrado");
    cy.get("#project-desc-input").type("Tablero del equipo de desarrollo");
    cy.get("#settings-save").click();

    cy.get("#settings-modal").should("have.class", "hidden");
    cy.get("#project-title").should("have.text", "Proyecto renombrado");

    cy.visitAs(owner.token, "/dashboard.html");
    cy.contains(".project-card", "Proyecto renombrado").should("contain", "Tablero del equipo de desarrollo");
  });

  it("el nombre no puede quedar vacio", () => {
    cy.visitAs(owner.token, `/board.html?project=${projectId}`);
    cy.get("#settings-btn").click();
    cy.get("#project-name-input").clear().type("   ");
    cy.get("#settings-save").click();

    cy.get("#settings-error").should("be.visible");
    cy.get("#project-title").should("have.text", "Proyecto original");
  });

  it("el miembro no ve el boton de ajustes", () => {
    cy.visitAs(member.token, `/board.html?project=${projectId}`);
    cy.get("#project-title").should("have.text", "Proyecto original");
    cy.get("#settings-btn").should("not.be.visible");
  });

  it("borrar el proyecto exige escribir su nombre exacto", () => {
    cy.visitAs(owner.token, `/board.html?project=${projectId}`);
    cy.get("#settings-btn").click();

    cy.get("#delete-project-btn").should("be.disabled");
    cy.get("#delete-confirm-input").type("proyecto original");
    cy.get("#delete-project-btn").should("be.disabled");
    cy.get("#delete-confirm-input").clear().type("Proyecto original");
    cy.get("#delete-project-btn").should("not.be.disabled");
  });

  it("el creador borra el proyecto y desaparece para todos", () => {
    cy.visitAs(owner.token, `/board.html?project=${projectId}`);
    cy.get("#settings-btn").click();
    cy.get("#delete-confirm-input").type("Proyecto original");
    cy.get("#delete-project-btn").click();

    cy.url().should("include", "dashboard.html");
    cy.get("#project-list").should("not.contain", "Proyecto original");

    cy.visitAs(member.token, "/dashboard.html");
    cy.get("#project-list").should("not.contain", "Proyecto original");
  });
});
