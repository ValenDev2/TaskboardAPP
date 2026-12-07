// notifications.js - Campanita de avisos (se usa en el tablero y en "Mis proyectos")
//
// Se inserta sola junto al nombre de usuario, consulta los avisos cada 30 segundos
// y, al tocar uno, lo marca como leido y abre la tarea. Tambien expone
// window.formatWhen() para mostrar "hace 5 min" en el feed de actividad.

(function () {
  const POLL_MS = 30000;
  const MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];

  function esc(str) {
    const div = document.createElement("div");
    div.textContent = str;
    return div.innerHTML;
  }

  // El servidor manda fechas sin zona horaria: son UTC.
  function parseDate(iso) {
    const hasZone = /(Z|[+-]\d\d:?\d\d)$/.test(iso);
    return new Date(hasZone ? iso : iso + "Z");
  }

  window.formatWhen = function (iso) {
    const d = parseDate(iso);
    const mins = Math.floor((Date.now() - d.getTime()) / 60000);
    if (mins < 1) return "ahora";
    if (mins < 60) return `hace ${mins} min`;
    if (mins < 60 * 24) return `hace ${Math.floor(mins / 60)} h`;
    const pad = (n) => String(n).padStart(2, "0");
    return `${d.getDate()} ${MESES[d.getMonth()]}, ${pad(d.getHours())}:${pad(d.getMinutes())}`;
  };

  if (!Api.getToken()) return;
  const anchor = document.getElementById("user-label");
  if (!anchor) return;

  const wrap = document.createElement("div");
  wrap.className = "bell-wrap";
  wrap.innerHTML = `
    <button type="button" class="bell-btn" id="bell-btn" aria-label="Notificaciones" aria-expanded="false">
      <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"/>
      </svg>
      <span class="bell-badge hidden" id="bell-badge">0</span>
    </button>
    <div class="bell-panel hidden" id="bell-panel">
      <div class="bell-head">
        <strong>Notificaciones</strong>
        <button type="button" class="bell-readall" id="bell-readall">Marcar todo como leído</button>
      </div>
      <div id="bell-list"></div>
    </div>`;
  anchor.parentNode.insertBefore(wrap, anchor);

  const btn = wrap.querySelector("#bell-btn");
  const badge = wrap.querySelector("#bell-badge");
  const panel = wrap.querySelector("#bell-panel");
  const list = wrap.querySelector("#bell-list");
  let items = [];

  function render(data) {
    items = data.items;
    badge.textContent = data.unread_count > 99 ? "99+" : String(data.unread_count);
    badge.classList.toggle("hidden", data.unread_count === 0);
    wrap.querySelector("#bell-readall").classList.toggle("hidden", data.unread_count === 0);

    if (items.length === 0) {
      list.innerHTML = `<p class="bell-empty">Todavía no tenés avisos.</p>`;
      return;
    }
    list.innerHTML = items.map((n) => `
      <button type="button" class="notif-item ${n.read ? "" : "unread"}" data-id="${n.id}">
        <span class="notif-text">${esc(n.text)}</span>
        <span class="notif-meta">${esc(n.project_name || "")} · ${window.formatWhen(n.created_at)}</span>
      </button>`).join("");
  }

  async function refresh() {
    try {
      render(await Api.listNotifications());
    } catch (err) {
      // Un fallo de red no debe romper la pagina: se reintenta en el proximo ciclo
    }
  }

  function setOpen(open) {
    panel.classList.toggle("hidden", !open);
    btn.setAttribute("aria-expanded", open ? "true" : "false");
    if (open) refresh();
  }

  btn.addEventListener("click", (e) => {
    e.stopPropagation();
    setOpen(panel.classList.contains("hidden"));
  });

  list.addEventListener("click", async (e) => {
    const el = e.target.closest(".notif-item");
    if (!el) return;
    const n = items.find((x) => x.id === Number(el.dataset.id));
    if (!n) return;
    try {
      if (!n.read) await Api.readNotification(n.id);
    } catch (err) { /* igual se abre la tarea */ }
    // Si te sacaron del proyecto ya no podes entrar: solo se marca como leido
    if (n.type === "member_removed") {
      refresh();
      return;
    }
    const task = n.task_id ? `&task=${n.task_id}` : "";
    window.location.href = `board.html?project=${n.project_id}${task}`;
  });

  wrap.querySelector("#bell-readall").addEventListener("click", async () => {
    try {
      await Api.readAllNotifications();
    } catch (err) { /* se reintenta al refrescar */ }
    refresh();
  });

  document.addEventListener("click", (e) => {
    if (!wrap.contains(e.target)) setOpen(false);
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !panel.classList.contains("hidden")) setOpen(false);
  });

  refresh();
  setInterval(() => { if (!document.hidden) refresh(); }, POLL_MS);
})();
