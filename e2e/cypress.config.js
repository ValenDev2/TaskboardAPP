const { defineConfig } = require("cypress");

module.exports = defineConfig({
  e2e: {
    // Por defecto contra la app local. Se puede cambiar con: --config baseUrl=...
    baseUrl: "http://localhost:8000",
    video: false,
    viewportWidth: 1280,
    viewportHeight: 800,
    // El plan gratuito de Render duerme el servicio: la primera carga puede tardar
    pageLoadTimeout: 120000,
    defaultCommandTimeout: 8000,
    supportFile: "cypress/support/e2e.js",
  },
});
