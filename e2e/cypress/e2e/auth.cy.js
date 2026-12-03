describe("Autenticacion", () => {
  it("registra una cuenta desde la interfaz y entra al dashboard", () => {
    const id = Date.now().toString(36);
    cy.visit("/");
    cy.get("#tab-register").click();
    cy.get("#reg-username").type(`nuevo_${id}`);
    cy.get("#reg-email").type(`nuevo_${id}@example.com`);
    cy.get("#reg-password").type("secreto123");
    cy.get("#form-register button[type=submit]").click();

    cy.url().should("include", "dashboard.html");
    cy.get("#user-label").should("contain", `nuevo_${id}`);
  });

  it("no permite registrar dos cuentas con el mismo email (sin distinguir mayusculas)", () => {
    cy.apiRegister("dup").then((user) => {
      cy.visit("/");
      cy.get("#tab-register").click();
      cy.get("#reg-username").type(`otro_${Date.now().toString(36)}`);
      cy.get("#reg-email").type(user.email.toUpperCase());
      cy.get("#reg-password").type("secreto123");
      cy.get("#form-register button[type=submit]").click();

      cy.get("#error-box").should("be.visible").and("contain", "ya está registrado");
      cy.url().should("not.include", "dashboard.html");
    });
  });

  it("permite iniciar sesion con el nombre de usuario", () => {
    cy.apiRegister("login").then((user) => {
      cy.visit("/");
      cy.get("#login-identifier").type(user.username);
      cy.get("#login-password").type(user.password);
      cy.get("#form-login button[type=submit]").click();

      cy.url().should("include", "dashboard.html");
      cy.get("#user-label").should("contain", user.username);
    });
  });

  it("permite iniciar sesion con el email, con cualquier capitalizacion", () => {
    cy.apiRegister("login").then((user) => {
      cy.visit("/");
      cy.get("#login-identifier").type(user.email.toUpperCase());
      cy.get("#login-password").type(user.password);
      cy.get("#form-login button[type=submit]").click();

      cy.url().should("include", "dashboard.html");
    });
  });

  it("muestra un error con la contrasena incorrecta", () => {
    cy.apiRegister("login").then((user) => {
      cy.visit("/");
      cy.get("#login-identifier").type(user.username);
      cy.get("#login-password").type("contrasena-incorrecta");
      cy.get("#form-login button[type=submit]").click();

      cy.get("#error-box").should("be.visible").and("contain", "incorrectos");
      cy.url().should("not.include", "dashboard.html");
    });
  });

  it("redirige al login si no hay sesion", () => {
    cy.visit("/dashboard.html");
    cy.url().should("not.include", "dashboard.html");
    cy.get("#form-login").should("be.visible");
  });

  it("cierra la sesion", () => {
    cy.apiRegister("logout").then((user) => {
      cy.visitAs(user.token, "/dashboard.html");
      cy.contains("button", "Cerrar sesión").click();

      cy.get("#form-login").should("be.visible");
      cy.window().then((win) => expect(win.localStorage.getItem("token")).to.be.null);
    });
  });
});
