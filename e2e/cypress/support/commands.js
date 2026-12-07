// Comandos reutilizables. Los datos de prueba se crean por API (rapido) y la
// interfaz se usa solo para lo que cada test quiere comprobar.

const PASSWORD = "secreto123";

// Crea un usuario unico por API. Con sufijo aleatorio, los tests no chocan entre
// si ni dejan de funcionar al repetirse (tambien sirve contra una base con datos).
Cypress.Commands.add("apiRegister", (prefix = "user") => {
  const id = `${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`;
  const username = `${prefix}_${id}`;
  const email = `${username}@example.com`;
  return cy
    .request("POST", "/api/auth/register", { username, email, password: PASSWORD })
    .then((res) => ({ username, email, password: PASSWORD, token: res.body.access_token }));
});

const authHeader = (token) => ({ Authorization: `Bearer ${token}` });

Cypress.Commands.add("apiCreateProject", (token, name = "Proyecto E2E") =>
  cy
    .request({ method: "POST", url: "/api/projects", body: { name }, headers: authHeader(token) })
    .its("body.id")
);

Cypress.Commands.add("apiCreateTask", (token, projectId, title) =>
  cy
    .request({
      method: "POST",
      url: `/api/projects/${projectId}/tasks`,
      body: { title },
      headers: authHeader(token),
    })
    .its("body")
);

Cypress.Commands.add("apiUpdateTask", (token, taskId, fields) =>
  cy
    .request({
      method: "PATCH",
      url: `/api/tasks/${taskId}`,
      body: fields,
      headers: authHeader(token),
    })
    .its("body")
);

Cypress.Commands.add("apiComment", (token, taskId, body) =>
  cy
    .request({
      method: "POST",
      url: `/api/tasks/${taskId}/comments`,
      body: { body },
      headers: authHeader(token),
    })
    .its("body")
);

Cypress.Commands.add("apiInvite", (token, projectId) =>
  cy
    .request({
      method: "POST",
      url: `/api/projects/${projectId}/invite`,
      headers: authHeader(token),
    })
    .its("body.code")
);

Cypress.Commands.add("apiJoin", (token, code) =>
  cy.request({
    method: "POST",
    url: "/api/projects/join",
    body: { code },
    headers: authHeader(token),
  })
);

// Abre una pagina con la sesion ya iniciada (sin pasar por la pantalla de login).
Cypress.Commands.add("visitAs", (token, path) =>
  cy.visit(path, {
    onBeforeLoad(win) {
      win.localStorage.setItem("token", token);
    },
  })
);

// Arrastra una tarjeta a una columna (status: backlog, in_progress, in_review, done).
// La app usa HTML5 drag and drop, que Cypress simula disparando los eventos a mano.
Cypress.Commands.add("dragTaskTo", (title, status) => {
  const dataTransfer = new DataTransfer();
  cy.contains(".task-card", title).trigger("dragstart", { dataTransfer });
  cy.get(`#col-${status}`).trigger("dragover", { dataTransfer }).trigger("drop", { dataTransfer });
});

Cypress.Commands.add("apiMoveTask", (token, taskId, status) =>
  cy
    .request({
      method: "PATCH",
      url: `/api/tasks/${taskId}/status`,
      body: { status },
      headers: authHeader(token),
    })
    .its("body")
);
