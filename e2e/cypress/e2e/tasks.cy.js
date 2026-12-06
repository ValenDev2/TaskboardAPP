// Editar, asignar, fecha limite y equipo.
//   Creador: edita, asigna a cualquier miembro y gestiona el equipo.
//   Miembro: puede "tomar" una tarea libre y soltar la propia; despues decide el creador.

describe("Edicion, responsable y fecha limite", () => {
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
    cy.then(() => cy.apiCreateProject(owner.token, "Proyecto del equipo")).then((id) => {
      projectId = id;
    });
    cy.then(() => cy.apiCreateTask(owner.token, projectId, "Disenar el logo")).then((t) => {
      task = t;
    });
    cy.then(() => cy.apiInvite(owner.token, projectId)).then((code) => {
      cy.apiJoin(member.token, code);
    });
  });

  it("el creador edita titulo, descripcion y fecha desde el detalle", () => {
    cy.visitAs(owner.token, `/board.html?project=${projectId}`);
    cy.contains(".task-card", "Disenar el logo").click();

    cy.get("#edit-title").clear().type("Disenar el logo final");
    cy.get("#edit-desc").type("Version vectorial");
    cy.get("#edit-due").type("2099-12-31");
    cy.get("#task-save").click();

    cy.get("#task-modal").should("have.class", "hidden");
    cy.contains(".task-card", "Disenar el logo final").should("contain", "Version vectorial").and("contain", "31 dic");

    cy.reload();
    cy.contains(".task-card", "Disenar el logo final").should("contain", "31 dic");
  });

  it("el creador asigna la tarea a un miembro", () => {
    cy.visitAs(owner.token, `/board.html?project=${projectId}`);
    cy.contains(".task-card", "Disenar el logo").should("contain", "Sin asignar").click();

    cy.get("#edit-assignee").select(member.username);
    cy.get("#task-save").click();

    cy.contains(".task-card", "Disenar el logo").should("contain", member.username).and("not.contain", "Sin asignar");
  });

  it("una tarea vencida se marca en rojo y deja de marcarse al pasar a Hecho", () => {
    cy.apiUpdateTask(owner.token, task.id, { due_date: "2020-01-15" });
    cy.visitAs(owner.token, `/board.html?project=${projectId}`);

    cy.contains(".task-card", "Disenar el logo").find(".task-due").should("have.class", "overdue").and("contain", "vencida");

    cy.dragTaskTo("Disenar el logo", "done");
    cy.contains(".task-card", "Disenar el logo").find(".task-due").should("not.have.class", "overdue");
  });

  it("el miembro toma una tarea libre desde la tarjeta", () => {
    cy.visitAs(member.token, `/board.html?project=${projectId}`);
    cy.contains(".task-card", "Disenar el logo").find(".task-take").click();

    cy.contains(".task-card", "Disenar el logo").should("contain", member.username);
    cy.contains(".task-card", "Disenar el logo").find(".task-take").should("not.exist");

    cy.reload();
    cy.contains(".task-card", "Disenar el logo").should("contain", member.username);
  });

  it("el miembro suelta su tarea desde el detalle", () => {
    cy.visitAs(member.token, `/board.html?project=${projectId}`);
    cy.contains(".task-card", "Disenar el logo").find(".task-take").click();

    cy.contains(".task-card", "Disenar el logo").click();
    cy.get("#task-release").click();
    cy.contains(".task-card", "Disenar el logo").should("contain", "Sin asignar");
  });

  it("el miembro ve el detalle de solo lectura y no puede editar", () => {
    cy.visitAs(member.token, `/board.html?project=${projectId}`);
    cy.contains(".task-card", "Disenar el logo").click();

    cy.get("#task-modal").should("not.have.class", "hidden");
    cy.get("#edit-title").should("not.exist");
    cy.get("#task-save").should("not.exist");
    cy.get("#task-modal-close").click();
    cy.get("#task-modal").should("have.class", "hidden");
  });

  it("una tarea asignada a otra persona no ofrece el boton Tomar al miembro", () => {
    cy.request({
      method: "GET",
      url: "/api/auth/me",
      headers: { Authorization: `Bearer ${owner.token}` },
    }).then((res) => {
      cy.request({
        method: "PATCH",
        url: `/api/tasks/${task.id}/assignee`,
        body: { user_id: res.body.id },
        headers: { Authorization: `Bearer ${owner.token}` },
      });
    });
    cy.visitAs(member.token, `/board.html?project=${projectId}`);

    cy.contains(".task-card", "Disenar el logo").should("contain", owner.username);
    cy.contains(".task-card", "Disenar el logo").find(".task-take").should("not.exist");
  });
});

describe("Equipo", () => {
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
    cy.then(() => cy.apiCreateProject(owner.token, "Proyecto del equipo")).then((id) => {
      projectId = id;
    });
    cy.then(() => cy.apiCreateTask(owner.token, projectId, "Tarea del miembro"));
    cy.then(() => cy.apiInvite(owner.token, projectId)).then((code) => {
      cy.apiJoin(member.token, code);
    });
  });

  it("cualquier miembro ve al equipo, pero solo el creador puede quitar gente", () => {
    cy.visitAs(member.token, `/board.html?project=${projectId}`);
    cy.get("#team-btn").click();

    cy.get(".member-row").should("have.length", 2);
    cy.get("#team-list").should("contain", owner.username).and("contain", member.username);
    cy.get(".member-remove").should("not.exist");
  });

  it("el creador saca a un miembro y sus tareas quedan sin responsable", () => {
    cy.visitAs(member.token, `/board.html?project=${projectId}`);
    cy.contains(".task-card", "Tarea del miembro").find(".task-take").click();

    cy.visitAs(owner.token, `/board.html?project=${projectId}`);
    cy.contains(".task-card", "Tarea del miembro").should("contain", member.username);

    cy.get("#team-btn").click();
    cy.contains(".member-row", member.username).find(".member-remove").click();

    cy.get(".member-row").should("have.length", 1);
    cy.get("#team-list").should("not.contain", member.username);
    cy.contains("#team-modal button", "Cerrar").click();
    cy.contains(".task-card", "Tarea del miembro").should("contain", "Sin asignar");
  });

  it("la persona que fue quitada pierde el acceso al proyecto", () => {
    cy.request({
      method: "GET",
      url: "/api/auth/me",
      headers: { Authorization: `Bearer ${member.token}` },
    }).then((res) => {
      cy.request({
        method: "DELETE",
        url: `/api/projects/${projectId}/members/${res.body.id}`,
        headers: { Authorization: `Bearer ${owner.token}` },
      });
    });
    cy.visitAs(member.token, "/dashboard.html");
    cy.get("#project-list").should("not.contain", "Proyecto del equipo");
  });
});
