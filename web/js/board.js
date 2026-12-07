// board.js - Logica del tablero Kanban
//
// Permisos:
//   Owner  - crea, edita y elimina tareas, las asigna a cualquier miembro,
//            las arrastra a cualquier columna, gestiona el equipo y el proyecto
//   Todos  - comentan las tareas (borra el autor o el owner)
//   Member - arrastra a "in_progress" o "in_review" (NO a "backlog" ni a "done"),
//            puede "tomar" una tarea sin responsable y soltar la que tiene
//            asignada. El owner decide si el trabajo esta bien.
// El servidor valida todo esto; el frontend solo evita mostrar acciones que fallarian.

if (!Api.getToken()) {
  window.location.href = "index.html";
}

const params = new URLSearchParams(window.location.search);
const PROJECT_ID = params.get("project");

const COLUMNS = [
  { status: "backlog",     label: "Backlog" },
  { status: "in_progress", label: "En curso" },
  { status: "in_review",   label: "En revision" },
  { status: "done",        label: "Hecho" },
];

// Estados a los que un member puede mover tareas
const MEMBER_ALLOWED = ["in_progress", "in_review"];

const MONTHS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];

let currentUserRole = null;
let currentUserId = null;
let allTasks = [];
let members = [];
let currentProject = null;

const isOwner = () => currentUserRole === "owner";

function showError(message) {
  const box = document.getElementById("error-box");
  box.textContent = message;
  box.classList.add("visible");
  setTimeout(() => box.classList.remove("visible"), 4000);
}

/** Error dentro de un modal (el aviso de arriba queda tapado por el fondo). */
function showModalError(boxId, message) {
  const box = document.getElementById(boxId);
  box.textContent = message;
  box.classList.add("visible");
  setTimeout(() => box.classList.remove("visible"), 4000);
}

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str;
  return div.innerHTML;
}

function logout() {
  Api.clearToken();
  window.location.href = "index.html";
}

// -- Fechas --
// due_date llega como "YYYY-MM-DD". Se compara como texto con la fecha local de hoy
// para evitar corrimientos por zona horaria.
function todayString() {
  const d = new Date();
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

function formatDue(dueDate) {
  const [, month, day] = dueDate.split("-");
  return `${parseInt(day, 10)} ${MONTHS[parseInt(month, 10) - 1]}`;
}

function dueBadge(task) {
  if (!task.due_date) return "";
  const today = todayString();
  let cls = "";
  let label = formatDue(task.due_date);
  if (task.status !== "done") {
    if (task.due_date < today) { cls = "overdue"; label += " (vencida)"; }
    else if (task.due_date === today) { cls = "today"; label = "Hoy"; }
  }
  return `<span class="task-due ${cls}">${label}</span>`;
}

function assigneeChip(task) {
  if (!task.assignee_id) {
    return `<span class="task-assignee unassigned"><span class="avatar"></span>Sin asignar</span>`;
  }
  const name = escapeHtml(task.assignee_username || "?");
  return `<span class="task-assignee"><span class="avatar">${name.charAt(0)}</span>${name}</span>`;
}

function commentsChip(task) {
  const n = task.comments_count || 0;
  if (!n) return "";
  return `<span class="task-comments">${n} ${n === 1 ? "comentario" : "comentarios"}</span>`;
}

// -- Render del tablero --
function renderColumns() {
  const board = document.getElementById("board");
  board.innerHTML = COLUMNS.map((col) => `
    <div class="column">
      <div class="column-head">
        <span>${col.label}</span>
        <span class="column-count" id="count-${col.status}">0</span>
      </div>
      <div class="column-body" id="col-${col.status}"
           ondragover="handleDragOver(event)"
           ondrop="handleDrop(event, '${col.status}')">
      </div>
      ${col.status === "backlog" && isOwner() ? `
        <button class="btn btn-ghost btn-small add-task-btn" onclick="toggleNewTaskForm()">
          + Nueva tarea
        </button>
      ` : ""}
    </div>
  `).join("");
}

function renderTasks() {
  COLUMNS.forEach((col) => {
    const container = document.getElementById(`col-${col.status}`);
    const tasksInColumn = allTasks.filter((t) => t.status === col.status);

    document.getElementById(`count-${col.status}`).textContent = tasksInColumn.length;

    if (tasksInColumn.length === 0) {
      container.innerHTML = `<div class="column-empty">Sin tareas</div>`;
      return;
    }

    container.innerHTML = tasksInColumn.map((task) => {
      const canTake = !task.assignee_id && task.status !== "done";
      return `
      <div class="task-card"
           draggable="true"
           onclick="openTaskModal(${task.id})"
           ondragstart="handleDragStart(event, ${task.id})">
        <p class="task-title">${escapeHtml(task.title)}</p>
        ${task.description ? `<p class="task-desc">${escapeHtml(task.description)}</p>` : ""}
        <div class="task-meta">${assigneeChip(task)}${dueBadge(task)}${commentsChip(task)}</div>
        <div class="task-footer">
          ${canTake ? `<button class="task-take" onclick="handleTake(event, ${task.id})">Tomar</button>` : "<span></span>"}
          ${isOwner() ? `
            <button class="task-delete" onclick="handleDeleteTask(event, ${task.id})" title="Eliminar">x</button>
          ` : ""}
        </div>
      </div>`;
    }).join("");
  });
}

/** Reemplaza una tarea en memoria por la version que devolvio el servidor. */
function replaceTask(updated) {
  allTasks = allTasks.map((t) => (t.id === updated.id ? updated : t));
  renderTasks();
}

// -- Drag and drop --
let draggedTaskId = null;

function handleDragStart(event, taskId) {
  draggedTaskId = taskId;
  event.dataTransfer.effectAllowed = "move";
}

function handleDragOver(event) {
  event.preventDefault();
}

async function handleDrop(event, newStatus) {
  event.preventDefault();
  if (draggedTaskId === null) return;

  const task = allTasks.find((t) => t.id === draggedTaskId);
  if (!task || task.status === newStatus) return;

  // Validacion en el frontend (el backend tambien valida)
  if (!isOwner() && !MEMBER_ALLOWED.includes(newStatus)) {
    showError("Solo podés mover tareas a 'En curso' o 'En revision'");
    draggedTaskId = null;
    return;
  }

  try {
    await Api.updateTaskStatus(draggedTaskId, newStatus);
    task.status = newStatus;
    renderTasks();
  } catch (err) {
    showError(err.message);
  }

  draggedTaskId = null;
}

// -- Crear tarea --
function toggleNewTaskForm() {
  document.getElementById("new-task-modal").classList.toggle("hidden");
}

async function handleCreateTask(event) {
  event.preventDefault();
  const title = document.getElementById("new-task-title").value;
  const description = document.getElementById("new-task-desc").value;
  const dueDate = document.getElementById("new-task-due").value;

  try {
    const task = await Api.createTask(PROJECT_ID, title, description || null, "backlog", dueDate || null);
    allTasks.push(task);
    renderTasks();
    document.getElementById("new-task-title").value = "";
    document.getElementById("new-task-desc").value = "";
    document.getElementById("new-task-due").value = "";
    toggleNewTaskForm();
  } catch (err) {
    showError(err.message);
  }
}

// -- Eliminar tarea --
async function handleDeleteTask(event, taskId) {
  event.stopPropagation();
  if (!confirm("Eliminar esta tarea? Esta accion no se puede deshacer.")) return;

  try {
    await Api.deleteTask(taskId);
    allTasks = allTasks.filter((t) => t.id !== taskId);
    renderTasks();
  } catch (err) {
    showError(err.message);
  }
}

// -- Tomar / soltar una tarea --
async function handleTake(event, taskId) {
  event.stopPropagation();
  try {
    replaceTask(await Api.assignTask(taskId, currentUserId));
  } catch (err) {
    showError(err.message);
  }
}

// -- Detalle y edicion de una tarea --
function closeTaskModal() {
  document.getElementById("task-modal").classList.add("hidden");
}

function openTaskModal(taskId) {
  const task = allTasks.find((t) => t.id === taskId);
  if (!task) return;

  const body = document.getElementById("task-modal-body");
  document.getElementById("modal-error").classList.remove("visible");

  if (isOwner()) {
    const options = [`<option value="">Sin asignar</option>`]
      .concat(members.map((m) =>
        `<option value="${m.user_id}" ${m.user_id === task.assignee_id ? "selected" : ""}>${escapeHtml(m.username)}</option>`
      )).join("");

    body.innerHTML = `
      <h2 style="font-size: 18px; margin-bottom: 18px;">Editar tarea</h2>
      <form onsubmit="handleSaveTask(event, ${task.id})">
        <div class="field">
          <label for="edit-title">Título</label>
          <input type="text" id="edit-title" required maxlength="200" value="${escapeHtml(task.title).replace(/"/g, "&quot;")}" />
        </div>
        <div class="field">
          <label for="edit-desc">Descripción</label>
          <textarea id="edit-desc" maxlength="2000">${escapeHtml(task.description || "")}</textarea>
        </div>
        <div class="field">
          <label for="edit-due">Fecha límite</label>
          <input type="date" id="edit-due" value="${task.due_date || ""}" />
        </div>
        <div class="field">
          <label for="edit-assignee">Responsable</label>
          <select id="edit-assignee">${options}</select>
        </div>
        <div class="actions-row" style="justify-content: flex-end;">
          <button type="button" class="btn btn-ghost btn-small" id="task-modal-close" onclick="closeTaskModal()">Cancelar</button>
          <button type="submit" class="btn btn-primary btn-small" id="task-save">Guardar</button>
        </div>
      </form>
      ${commentsSectionHtml(task.id)}`;
  } else {
    const mine = task.assignee_id === currentUserId;
    const canAct = task.status !== "done" && (!task.assignee_id || mine);
    const action = !canAct ? "" : mine
      ? `<button class="btn btn-ghost btn-small" id="task-release" onclick="handleRelease(${task.id})">Soltar tarea</button>`
      : `<button class="btn btn-primary btn-small" id="task-take" onclick="handleTakeFromModal(${task.id})">Tomar tarea</button>`;

    body.innerHTML = `
      <h2 style="font-size: 18px;">${escapeHtml(task.title)}</h2>
      <div class="detail-label">Descripción</div>
      <p class="detail-text">${task.description ? escapeHtml(task.description) : "Sin descripción"}</p>
      <div class="detail-label">Responsable</div>
      <div>${assigneeChip(task)}</div>
      <div class="detail-label">Fecha límite</div>
      <div>${task.due_date ? dueBadge(task) : '<span class="muted">Sin fecha</span>'}</div>
      <div class="actions-row" style="justify-content: flex-end; margin-top: 22px;">
        <button class="btn btn-ghost btn-small" id="task-modal-close" onclick="closeTaskModal()">Cerrar</button>
        ${action}
      </div>
      ${commentsSectionHtml(task.id)}`;
  }

  document.getElementById("task-modal").classList.remove("hidden");
  loadComments(task.id);
}

// -- Comentarios --
function commentsSectionHtml(taskId) {
  return `
    <div class="comments">
      <div class="detail-label">Comentarios</div>
      <div id="comments-list"><p class="muted">Cargando…</p></div>
      <div class="comment-form">
        <textarea id="comment-input" maxlength="1000" placeholder="Escribí un comentario"></textarea>
        <button type="button" class="btn btn-primary btn-small" id="comment-send" onclick="handleComment(${taskId})">Comentar</button>
      </div>
    </div>`;
}

/** created_at llega sin zona horaria (es UTC): se marca como UTC y se muestra en hora local. */
function formatCommentDate(createdAt) {
  const hasZone = /(Z|[+-]\d\d:?\d\d)$/.test(createdAt);
  const d = new Date(hasZone ? createdAt : createdAt + "Z");
  const pad = (n) => String(n).padStart(2, "0");
  return `${d.getDate()} ${MONTHS[d.getMonth()]}, ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function renderComments(comments) {
  const list = document.getElementById("comments-list");
  if (!list) return;
  if (comments.length === 0) {
    list.innerHTML = `<p class="muted" style="padding: 10px 0;">Todavía no hay comentarios.</p>`;
    return;
  }
  list.innerHTML = comments.map((c) => `
    <div class="comment">
      <div class="comment-head">
        <span class="comment-author">${escapeHtml(c.username)}</span>
        <span class="comment-date">${formatCommentDate(c.created_at)}</span>
        ${c.user_id === currentUserId || isOwner()
          ? `<button class="comment-delete" onclick="handleDeleteComment(${c.id}, ${c.task_id})" title="Borrar">x</button>`
          : ""}
      </div>
      <p class="comment-body">${escapeHtml(c.body)}</p>
    </div>`).join("");
}

async function loadComments(taskId) {
  try {
    renderComments(await Api.listComments(taskId));
  } catch (err) {
    showModalError("modal-error", err.message);
  }
}

/** Mantiene el contador de la tarjeta al dia sin recargar todo el tablero. */
function setCommentsCount(taskId, count) {
  const task = allTasks.find((t) => t.id === taskId);
  if (task) {
    task.comments_count = count;
    renderTasks();
  }
}

async function handleComment(taskId) {
  const input = document.getElementById("comment-input");
  const body = input.value.trim();
  if (!body) return;
  try {
    await Api.createComment(taskId, body);
    input.value = "";
    const comments = await Api.listComments(taskId);
    renderComments(comments);
    setCommentsCount(taskId, comments.length);
  } catch (err) {
    showModalError("modal-error", err.message);
  }
}

async function handleDeleteComment(commentId, taskId) {
  try {
    await Api.deleteComment(commentId);
    const comments = await Api.listComments(taskId);
    renderComments(comments);
    setCommentsCount(taskId, comments.length);
  } catch (err) {
    showModalError("modal-error", err.message);
  }
}

async function handleSaveTask(event, taskId) {
  event.preventDefault();
  const task = allTasks.find((t) => t.id === taskId);
  const newAssignee = document.getElementById("edit-assignee").value;
  const assigneeId = newAssignee === "" ? null : parseInt(newAssignee, 10);

  try {
    let updated = await Api.updateTask(taskId, {
      title: document.getElementById("edit-title").value,
      description: document.getElementById("edit-desc").value || null,
      due_date: document.getElementById("edit-due").value || null,
    });
    if (assigneeId !== task.assignee_id) {
      updated = await Api.assignTask(taskId, assigneeId);
    }
    replaceTask(updated);
    closeTaskModal();
  } catch (err) {
    showModalError("modal-error", err.message);
  }
}

async function handleTakeFromModal(taskId) {
  try {
    replaceTask(await Api.assignTask(taskId, currentUserId));
    closeTaskModal();
  } catch (err) {
    showModalError("modal-error", err.message);
  }
}

async function handleRelease(taskId) {
  try {
    replaceTask(await Api.assignTask(taskId, null));
    closeTaskModal();
  } catch (err) {
    showModalError("modal-error", err.message);
  }
}

// -- Equipo --
function renderTeam() {
  const list = document.getElementById("team-list");
  list.innerHTML = members.map((m) => {
    const name = escapeHtml(m.username);
    const owner = m.role === "owner";
    return `
      <div class="member-row">
        <span class="avatar">${name.charAt(0)}</span>
        <span class="member-name">${name}${m.user_id === currentUserId ? ' <span class="muted">(vos)</span>' : ""}</span>
        <span class="member-role ${owner ? "owner" : ""}">${owner ? "Creador" : "Miembro"}</span>
        ${isOwner() && !owner ? `<button class="member-remove" onclick="handleRemoveMember(${m.user_id})">Quitar</button>` : ""}
      </div>`;
  }).join("");
}

async function openTeamModal() {
  document.getElementById("team-error").classList.remove("visible");
  try {
    members = await Api.listMembers(PROJECT_ID);
  } catch (err) {
    showError(err.message);
    return;
  }
  renderTeam();
  document.getElementById("team-modal").classList.remove("hidden");
}

function closeTeamModal() {
  document.getElementById("team-modal").classList.add("hidden");
}

async function handleRemoveMember(userId) {
  const member = members.find((m) => m.user_id === userId);
  if (!confirm(`Quitar a ${member.username} del proyecto? Sus tareas quedan sin responsable.`)) return;

  try {
    await Api.removeMember(PROJECT_ID, userId);
    members = members.filter((m) => m.user_id !== userId);
    // Sus tareas quedaron sin responsable en el servidor: se refresca el tablero
    allTasks = await Api.listTasks(PROJECT_ID);
    renderTeam();
    renderTasks();
  } catch (err) {
    showModalError("team-error", err.message);
  }
}

// -- Ajustes del proyecto (solo owner) --
function openSettingsModal() {
  document.getElementById("settings-error").classList.remove("visible");
  document.getElementById("project-name-input").value = currentProject.name;
  document.getElementById("project-desc-input").value = currentProject.description || "";
  document.getElementById("delete-confirm-input").value = "";
  updateDeleteButton();
  document.getElementById("settings-modal").classList.remove("hidden");
}

function closeSettingsModal() {
  document.getElementById("settings-modal").classList.add("hidden");
}

async function handleSaveProject(event) {
  event.preventDefault();
  try {
    currentProject = await Api.updateProject(PROJECT_ID, {
      name: document.getElementById("project-name-input").value,
      description: document.getElementById("project-desc-input").value || null,
    });
    document.getElementById("project-title").textContent = currentProject.name;
    closeSettingsModal();
  } catch (err) {
    showModalError("settings-error", err.message);
  }
}

/** El boton de borrar solo se habilita al escribir el nombre exacto del proyecto. */
function updateDeleteButton() {
  const typed = document.getElementById("delete-confirm-input").value;
  document.getElementById("delete-project-btn").disabled = typed !== currentProject.name;
}

async function handleDeleteProject() {
  try {
    await Api.deleteProject(PROJECT_ID);
    window.location.href = "dashboard.html";
  } catch (err) {
    showModalError("settings-error", err.message);
  }
}

// -- Invitaciones --
async function handleInvite() {
  try {
    const invitation = await Api.createInvitation(PROJECT_ID);
    document.getElementById("invite-code-box").textContent = invitation.code;
    document.getElementById("invite-result").classList.remove("hidden");
  } catch (err) {
    showError(err.message);
  }
}

function copyInviteCode() {
  const code = document.getElementById("invite-code-box").textContent;
  navigator.clipboard.writeText(code);
}

// -- Carga inicial --
/** Si la URL trae ?task=ID (viene de un aviso de la campanita), abre esa tarea. */
function openTaskFromLink() {
  const params = new URLSearchParams(window.location.search);
  const taskId = Number(params.get("task"));
  if (!taskId) return;
  // Se saca de la URL para que al recargar no vuelva a abrirse
  params.delete("task");
  window.history.replaceState(null, "", `${window.location.pathname}?${params.toString()}`);
  if (allTasks.some((t) => t.id === taskId)) openTaskModal(taskId);
}

async function loadBoard() {
  try {
    const [project, user, tasks, team] = await Promise.all([
      Api.request(`/projects/${PROJECT_ID}`),
      Api.getMe(),
      Api.listTasks(PROJECT_ID),
      Api.listMembers(PROJECT_ID),
    ]);

    currentProject = project;
    currentUserRole = project.my_role;
    currentUserId = user.id;
    allTasks = tasks;
    members = team;

    document.getElementById("project-title").textContent = project.name;
    document.getElementById("user-label").textContent = user.username;

    if (isOwner()) {
      document.getElementById("invite-btn").classList.remove("hidden");
      document.getElementById("settings-btn").classList.remove("hidden");
    }

    renderColumns();
    renderTasks();
    openTaskFromLink();
  } catch (err) {
    showError(err.message);
  }
}

loadBoard();

// -- Actividad del proyecto --
function closeActivityModal() {
  document.getElementById("activity-modal").classList.add("hidden");
}

async function openActivityModal() {
  const list = document.getElementById("activity-list");
  list.innerHTML = `<p class="muted">Cargando…</p>`;
  document.getElementById("activity-modal").classList.remove("hidden");
  try {
    const events = await Api.listActivity(currentProject.id);
    if (events.length === 0) {
      list.innerHTML = `<p class="muted">Todavía no pasó nada en este proyecto.</p>`;
      return;
    }
    list.innerHTML = events.map((e) => `
      <div class="activity-item">
        <span class="activity-text">${escapeHtml(e.text)}</span>
        <span class="activity-when">${window.formatWhen(e.created_at)}</span>
      </div>`).join("");
  } catch (err) {
    list.innerHTML = "";
    showError(err.message);
  }
}

// -- Cerrar modales: boton X, clic fuera de la caja y tecla Escape --
const MODAL_CLOSERS = {
  "new-task-modal": () => toggleNewTaskForm(),
  "task-modal": () => closeTaskModal(),
  "settings-modal": () => closeSettingsModal(),
  "team-modal": () => closeTeamModal(),
  "invite-modal": () => closeInviteModal(),
  "activity-modal": () => closeActivityModal(),
};

function closeOpenModal() {
  for (const [id, close] of Object.entries(MODAL_CLOSERS)) {
    const el = document.getElementById(id);
    if (el && !el.classList.contains("hidden")) {
      close();
      return true;
    }
  }
  return false;
}

function setupModalClosing() {
  for (const [id, close] of Object.entries(MODAL_CLOSERS)) {
    const overlay = document.getElementById(id);
    if (!overlay) continue;
    const box = overlay.querySelector(".modal-box");
    const x = document.createElement("button");
    x.type = "button";
    x.className = "modal-x";
    x.setAttribute("aria-label", "Cerrar");
    x.textContent = "×";
    x.addEventListener("click", close);
    box.prepend(x);

    // Solo cierra si el clic empezo y termino en el fondo (no al seleccionar texto).
    let downOnOverlay = false;
    overlay.addEventListener("mousedown", (e) => { downOnOverlay = e.target === overlay; });
    overlay.addEventListener("click", (e) => {
      if (e.target === overlay && downOnOverlay) close();
    });
  }
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") closeOpenModal();
  });
}

setupModalClosing();
