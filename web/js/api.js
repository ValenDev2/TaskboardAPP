// api.js - Centraliza toda la comunicacion con la API (mismo origen, bajo /api)
//
// Por qué un archivo separado: así ninguna otra parte del código
// repite la URL del servidor ni la lógica de agregar el token.
// Si el día de mañana cambia la URL del servidor, se edita en un solo lugar.

const API_URL = "/api";

const Api = {
  /** Devuelve el token guardado, o null si no hay sesión. */
  getToken() {
    return localStorage.getItem("token");
  },

  /** Guarda el token después del login/registro. */
  setToken(token) {
    localStorage.setItem("token", token);
  },

  /** Borra la sesión (logout). */
  clearToken() {
    localStorage.removeItem("token");
  },

  /**
   * Hace un request al backend agregando el header de autenticación
   * automáticamente si hay un token guardado.
   *
   * @param {string} path - ej: "/projects"
   * @param {object} options - método, body, etc.
   */
  async request(path, options = {}) {
    const headers = { "Content-Type": "application/json", ...options.headers };
    const token = this.getToken();
    if (token) headers["Authorization"] = `Bearer ${token}`;

    const response = await fetch(`${API_URL}${path}`, { ...options, headers });

    // El servidor puede devolver 204 (sin contenido) en deletes
    const data = response.status === 204 ? null : await response.json();

    if (!response.ok) {
      // FastAPI manda el error en el campo "detail"
      const message = data?.detail || "Ocurrió un error inesperado";
      throw new Error(typeof message === "string" ? message : JSON.stringify(message));
    }

    return data;
  },

  // ── Auth ────────────────────────────────────────────────────────────
  register(username, email, password) {
    return this.request("/auth/register", {
      method: "POST",
      body: JSON.stringify({ username, email, password }),
    });
  },

  login(identifier, password) {
    return this.request("/auth/login", {
      method: "POST",
      body: JSON.stringify({ identifier, password }),
    });
  },

  getMe() {
    return this.request("/auth/me");
  },

  // ── Proyectos ───────────────────────────────────────────────────────
  listProjects() {
    return this.request("/projects");
  },

  createProject(name, description) {
    return this.request("/projects", {
      method: "POST",
      body: JSON.stringify({ name, description }),
    });
  },

  joinProject(code) {
    return this.request("/projects/join", {
      method: "POST",
      body: JSON.stringify({ code }),
    });
  },

  createInvitation(projectId) {
    return this.request(`/projects/${projectId}/invite`, { method: "POST" });
  },

  updateProject(projectId, fields) {
    return this.request(`/projects/${projectId}`, {
      method: "PATCH",
      body: JSON.stringify(fields),
    });
  },

  deleteProject(projectId) {
    return this.request(`/projects/${projectId}`, { method: "DELETE" });
  },

  listMembers(projectId) {
    return this.request(`/projects/${projectId}/members`);
  },

  removeMember(projectId, userId) {
    return this.request(`/projects/${projectId}/members/${userId}`, { method: "DELETE" });
  },

  // ── Tareas ──────────────────────────────────────────────────────────
  listTasks(projectId) {
    return this.request(`/projects/${projectId}/tasks`);
  },

  createTask(projectId, title, description, status = "backlog", dueDate = null) {
    return this.request(`/projects/${projectId}/tasks`, {
      method: "POST",
      body: JSON.stringify({ title, description, status, due_date: dueDate }),
    });
  },

  /** Edita titulo, descripcion y/o fecha limite (solo owner). */
  updateTask(taskId, fields) {
    return this.request(`/tasks/${taskId}`, {
      method: "PATCH",
      body: JSON.stringify(fields),
    });
  },

  /** userId = null deja la tarea sin responsable. */
  assignTask(taskId, userId) {
    return this.request(`/tasks/${taskId}/assignee`, {
      method: "PATCH",
      body: JSON.stringify({ user_id: userId }),
    });
  },

  updateTaskStatus(taskId, status) {
    return this.request(`/tasks/${taskId}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    });
  },

  // ── Comentarios ─────────────────────────────────────────────────────
  listComments(taskId) {
    return this.request(`/tasks/${taskId}/comments`);
  },

  createComment(taskId, body) {
    return this.request(`/tasks/${taskId}/comments`, {
      method: "POST",
      body: JSON.stringify({ body }),
    });
  },

  deleteComment(commentId) {
    return this.request(`/comments/${commentId}`, { method: "DELETE" });
  },

  // ── Actividad y notificaciones ──────────────────────────────────────
  listActivity(projectId) {
    return this.request(`/projects/${projectId}/activity`);
  },

  listNotifications() {
    return this.request("/notifications");
  },

  readNotification(id) {
    return this.request(`/notifications/${id}/read`, { method: "POST" });
  },

  readAllNotifications() {
    return this.request("/notifications/read-all", { method: "POST" });
  },

  deleteTask(taskId) {
    return this.request(`/tasks/${taskId}`, { method: "DELETE" });
  },
};
