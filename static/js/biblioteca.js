(function () {
  "use strict";

  const API = "";
  const toastEl = document.getElementById("toast");
  const authScreen = document.getElementById("auth-screen");
  const appScreen = document.getElementById("app-screen");
  const modalSinopsis = document.getElementById("modal-sinopsis");
  const modalMasInfo = document.getElementById("modal-mas-info");
  let currentUser = null;

  // --- Tema claro / oscuro
  const THEME_KEY = "biblioteca-theme";
  function getTheme() {
    return localStorage.getItem(THEME_KEY) || "light";
  }
  function setTheme(theme) {
    theme = theme === "dark" ? "dark" : "light";
    localStorage.setItem(THEME_KEY, theme);
    document.documentElement.setAttribute("data-theme", theme);
    const label = document.querySelectorAll(".theme-toggle");
    label.forEach((el) => { el.textContent = theme === "dark" ? "☀️" : "🌙"; });
  }
  function toggleTheme() {
    setTheme(getTheme() === "dark" ? "light" : "dark");
  }
  document.documentElement.setAttribute("data-theme", getTheme());
  setTheme(getTheme());
  document.getElementById("theme-toggle-auth").addEventListener("click", toggleTheme);
  document.getElementById("theme-toggle-app").addEventListener("click", toggleTheme);

  function showToast(message, type = "") {
    toastEl.textContent = message;
    toastEl.className = "toast show " + type;
    clearTimeout(toastEl._tid);
    toastEl._tid = setTimeout(() => toastEl.classList.remove("show"), 3500);
  }

  function escapeHtml(s) {
    const div = document.createElement("div");
    div.textContent = s;
    return div.innerHTML;
  }

  async function api(method, path, body) {
    const opts = { method, headers: {} };
    if (body && (method === "POST" || method === "PUT")) {
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(body);
    }
    opts.credentials = "same-origin";
    const r = await fetch(API + path, opts);
    const data = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error(data.error || r.statusText || "Error");
    return data;
  }

  async function checkSession() {
    try {
      const { user } = await api("GET", "/sesion");
      currentUser = user;
      if (user) {
        authScreen.classList.add("hidden");
        appScreen.classList.remove("hidden");
        document.getElementById("user-name").textContent = user.nombre;
        if (user.es_admin) {
          document.querySelectorAll(".admin-only").forEach((el) => el.classList.remove("hidden"));
        }
        loadCatalogo();
      } else {
        authScreen.classList.remove("hidden");
        appScreen.classList.add("hidden");
      }
    } catch (_) {
      authScreen.classList.remove("hidden");
      appScreen.classList.add("hidden");
    }
  }

  // --- Auth forms
  document.querySelectorAll(".auth-tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      const mode = tab.dataset.mode;
      document.querySelectorAll(".auth-tab").forEach((t) => t.classList.remove("active"));
      tab.classList.add("active");
      document.getElementById("form-login").classList.toggle("hidden", mode !== "login");
      document.getElementById("form-register").classList.toggle("hidden", mode !== "register");
    });
  });

  document.getElementById("form-login").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      await api("POST", "/login", { rut: fd.get("rut").trim(), password: fd.get("password") });
      showToast("Sesión iniciada.", "success");
      await checkSession();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.getElementById("form-register").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      await api("POST", "/registro", {
        rut: fd.get("rut").trim(),
        nombre: fd.get("nombre").trim(),
        password: fd.get("password"),
      });
      showToast("Registro correcto. Inicia sesión.", "success");
      document.querySelector('.auth-tab[data-mode="login"]').click();
      e.target.reset();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.getElementById("btn-logout").addEventListener("click", async () => {
    try {
      await api("POST", "/logout");
      currentUser = null;
      await checkSession();
    } catch (_) {}
  });

  // --- Nav views
  document.querySelectorAll(".nav-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const view = btn.dataset.view;
      document.querySelectorAll(".nav-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      document.querySelectorAll(".view").forEach((v) => v.classList.remove("active"));
      const panel = document.getElementById("view-" + view);
      if (panel) panel.classList.add("active");
      if (view === "catalogo") loadCatalogo();
      if (view === "mis-prestamos") loadMisPrestamos();
      if (view === "admin") {
        document.querySelector(".admin-tab.active")?.click();
        loadAdminUsuarios();
        loadAdminPrestamos();
      }
    });
  });

  // --- Catálogo Netflix + long-press sinopsis
  const catalogoGrid = document.getElementById("catalogo-grid");
  const colores = ["#a855f7", "#ff6b6b", "#6bcbff", "#ffd93d", "#6ee7b7", "#f97316"];

  function getColor(index) {
    return colores[index % colores.length];
  }

  function showModalSinopsis(libro) {
    document.getElementById("modal-titulo").textContent = libro.titulo;
    document.getElementById("modal-autor").textContent = libro.autor;
    document.getElementById("modal-sinopsis-text").textContent =
      libro.sinopsis || "Sin sinopsis.";
    document.getElementById("modal-stock").textContent =
      "Stock: " + libro.stock + (libro.stock > 0 ? " (disponible)" : " (no disponible)");
    modalSinopsis.classList.remove("hidden");
  }

  function closeModalSinopsis() {
    modalSinopsis.classList.add("hidden");
  }

  modalSinopsis.querySelector(".modal-backdrop").addEventListener("click", closeModalSinopsis);
  modalSinopsis.querySelector(".modal-close").addEventListener("click", closeModalSinopsis);

  function buildLibroCard(libro, index) {
    const div = document.createElement("div");
    div.className = "libro-card";
    div.dataset.libroId = libro.id;
    const inicial = (libro.titulo || "?").charAt(0).toUpperCase();
    const color = getColor(index);
    const hasCover = libro.cover_url && libro.cover_url.trim() !== "";
    const portadaContent = hasCover
      ? `<img class="portada-img" loading="lazy" src="${escapeHtml(libro.cover_url)}" alt="">`
      : `<span class="portada-inicial">${inicial}</span>`;
    const sinopsisText = (libro.sinopsis || "Sin sinopsis.").trim();
    div.innerHTML = `
      <div class="portada ${hasCover ? "has-img" : ""}" style="${hasCover ? "" : "background: var(--surface);"}">
        ${portadaContent}
        <div class="sinopsis-overlay" role="region" aria-label="Sinopsis">
          <p class="sinopsis-text">${escapeHtml(sinopsisText)}</p>
        </div>
      </div>
      <div class="info">
        <strong>${escapeHtml(libro.titulo)}</strong>
        <span>${escapeHtml(libro.autor)}</span>
      </div>
      <span class="badge ${libro.stock > 0 ? "stock-ok" : "stock-zero"}">${libro.stock > 0 ? "Disponible" : "Sin stock"}</span>
      <div class="card-actions">
        <button type="button" class="btn-pedir">Pedir</button>
        <button type="button" class="secondary btn-mas-info">Más info</button>
      </div>
    `;
    const portada = div.querySelector(".portada");
    if (hasCover && portada.querySelector(".portada-img")) {
      const img = portada.querySelector(".portada-img");
      img.onerror = function () {
        img.remove();
        const span = document.createElement("span");
        span.className = "portada-inicial";
        span.textContent = inicial;
        portada.appendChild(span);
        portada.classList.remove("has-img");
      };
    }
    div.querySelector(".btn-pedir").addEventListener("click", (e) => {
      e.stopPropagation();
      if (currentUser && libro.stock > 0) pedirPrestamo(libro.id);
    });
    div.querySelector(".btn-mas-info").addEventListener("click", (e) => {
      e.stopPropagation();
      showMasInfo(libro);
    });
    return div;
  }

  function showMasInfo(libro) {
    document.getElementById("mas-info-titulo").textContent = libro.titulo;
    document.getElementById("mas-info-autor").textContent = libro.autor;
    document.getElementById("mas-info-loading").classList.remove("hidden");
    document.getElementById("mas-info-content").classList.add("hidden");
    document.getElementById("mas-info-content").innerHTML = "";
    modalMasInfo.classList.remove("hidden");
    fetch(API + "/libros/" + libro.id + "/mas-info", { credentials: "same-origin" })
      .then((r) => r.json())
      .then((data) => {
        document.getElementById("mas-info-loading").classList.add("hidden");
        const content = document.getElementById("mas-info-content");
        content.classList.remove("hidden");
        let html = "<p>" + escapeHtml(data.descripcion || "Sin descripción adicional.") + "</p>";
        if (data.recomendacion_ia) {
          html += '<div class="recomendacion-ia"><strong>Recomendación:</strong><p>' + escapeHtml(data.recomendacion_ia) + "</p></div>";
        }
        content.innerHTML = html;
      })
      .catch(() => {
        document.getElementById("mas-info-loading").classList.add("hidden");
        document.getElementById("mas-info-content").classList.remove("hidden");
        document.getElementById("mas-info-content").innerHTML = "<p>No se pudo cargar más información.</p>";
      });
  }

  modalMasInfo.querySelector(".modal-backdrop").addEventListener("click", () => modalMasInfo.classList.add("hidden"));
  document.getElementById("mas-info-cerrar").addEventListener("click", () => modalMasInfo.classList.add("hidden"));

  async function loadCatalogo() {
    try {
      const list = await api("GET", "/libros");
      catalogoGrid.innerHTML = "";
      if (!list.length) {
        catalogoGrid.innerHTML = '<p class="lista empty">No hay libros en el catálogo.</p>';
        return;
      }
      list.forEach((libro, i) => catalogoGrid.appendChild(buildLibroCard(libro, i)));
    } catch (e) {
      catalogoGrid.innerHTML = '<p class="lista empty">Error al cargar catálogo.</p>';
    }
  }

  async function pedirPrestamo(libroId) {
    try {
      await api("POST", "/prestamos", { libro_id: libroId });
      showToast("Préstamo registrado. Revisa Mis préstamos.", "success");
      loadCatalogo();
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  // --- Mis préstamos
  const listaMisPrestamos = document.getElementById("lista-mis-prestamos");
  const soloActivos = document.getElementById("solo-activos");

  async function loadMisPrestamos() {
    const activos = soloActivos.checked ? "?activos=1" : "";
    try {
      const list = await api("GET", "/prestamos" + activos);
      if (!list.length) {
        listaMisPrestamos.innerHTML = '<p class="empty">No tienes préstamos.</p>';
        listaMisPrestamos.classList.add("empty");
        return;
      }
      listaMisPrestamos.classList.remove("empty");
      const html = await Promise.all(
        list.map(async (p) => {
          let libro = "—";
          try {
            const l = await api("GET", "/libros/" + p.libro_id);
            libro = l.titulo + " · " + l.autor;
          } catch (_) {}
          const fecha = p.fecha ? new Date(p.fecha).toLocaleString("es-CL") : "";
          const btn = p.devuelto
            ? ""
            : `<button type="button" data-prestamo-id="${p.id}">Devolver</button>`;
          return `<div class="item">
            <div class="info">
              <strong>${escapeHtml(libro)}</strong>
              <span class="meta">${fecha}</span>
            </div>
            <span class="badge ${p.devuelto ? "devuelto" : "activo"}">${p.devuelto ? "Devuelto" : "Activo"}</span>
            ${btn}
          </div>`;
        })
      ).then((arr) => arr.join(""));
      listaMisPrestamos.innerHTML = html;
      listaMisPrestamos.querySelectorAll("button[data-prestamo-id]").forEach((b) => {
        b.addEventListener("click", () => devolverPrestamo(parseInt(b.dataset.prestamoId, 10)));
      });
    } catch (e) {
      listaMisPrestamos.innerHTML = '<p class="empty">Error al cargar.</p>';
      listaMisPrestamos.classList.add("empty");
    }
  }

  async function devolverPrestamo(id) {
    try {
      await api("POST", "/prestamos/" + id + "/devolucion");
      showToast("Préstamo devuelto.", "success");
      loadMisPrestamos();
      loadCatalogo();
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  soloActivos.addEventListener("change", loadMisPrestamos);

  // --- Admin
  document.querySelectorAll(".admin-tab").forEach((tab) => {
    tab.addEventListener("click", () => {
      const panel = tab.dataset.admin;
      document.querySelectorAll(".admin-tab").forEach((t) => t.classList.remove("active"));
      tab.classList.add("active");
      document.querySelectorAll(".admin-panel").forEach((p) => p.classList.add("hidden"));
      const el = document.getElementById("admin-" + panel);
      if (el) el.classList.remove("hidden");
      if (panel === "usuarios") loadAdminUsuarios();
      if (panel === "prestamos") loadAdminPrestamos();
    });
  });

  document.getElementById("form-libro").addEventListener("submit", async (e) => {
    e.preventDefault();
    const fd = new FormData(e.target);
    try {
      await api("POST", "/libros", {
        titulo: fd.get("titulo").trim(),
        autor: fd.get("autor").trim(),
        sinopsis: fd.get("sinopsis").trim() || undefined,
        cover_url: fd.get("cover_url").trim() || undefined,
        stock: parseInt(fd.get("stock"), 10) || 0,
      });
      showToast("Libro agregado.", "success");
      e.target.reset();
      loadCatalogo();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  const listaAdminUsuarios = document.getElementById("lista-admin-usuarios");
  async function loadAdminUsuarios() {
    if (!currentUser?.es_admin) return;
    try {
      const list = await api("GET", "/usuarios");
      if (!list.length) {
        listaAdminUsuarios.innerHTML = '<p class="empty">No hay usuarios.</p>';
        return;
      }
      listaAdminUsuarios.innerHTML = list
        .map(
          (u) =>
            `<div class="item">
              <div class="info">
                <strong>${escapeHtml(u.nombre)}</strong>
                <span class="meta">RUT: ${escapeHtml(u.rut)} · ${u.es_admin ? "Admin" : "Usuario"}</span>
              </div>
            </div>`
        )
        .join("");
    } catch (_) {
      listaAdminUsuarios.innerHTML = '<p class="empty">Solo administradores.</p>';
    }
  }

  const listaAdminPrestamos = document.getElementById("lista-admin-prestamos");
  const adminSoloActivos = document.getElementById("admin-solo-activos");
  async function loadAdminPrestamos() {
    if (!currentUser?.es_admin) return;
    const activos = adminSoloActivos.checked ? "?activos=1" : "";
    try {
      const list = await api("GET", "/prestamos" + activos);
      if (!list.length) {
        listaAdminPrestamos.innerHTML = '<p class="empty">No hay préstamos.</p>';
        return;
      }
      const html = await Promise.all(
        list.map(async (p) => {
          let usuario = "—", libro = "—";
          try {
            const [u, l] = await Promise.all([
              api("GET", "/usuarios/" + p.usuario_id),
              api("GET", "/libros/" + p.libro_id),
            ]);
            usuario = u.nombre;
            libro = l.titulo + " · " + l.autor;
          } catch (_) {}
          const fecha = p.fecha ? new Date(p.fecha).toLocaleString("es-CL") : "";
          const btn = p.devuelto ? "" : `<button type="button" data-prestamo-id="${p.id}">Devolver</button>`;
          return `<div class="item">
            <div class="info">
              <strong>${escapeHtml(usuario)} — ${escapeHtml(libro)}</strong>
              <span class="meta">${fecha}</span>
            </div>
            <span class="badge ${p.devuelto ? "devuelto" : "activo"}">${p.devuelto ? "Devuelto" : "Activo"}</span>
            ${btn}
          </div>`;
        })
      ).then((arr) => arr.join(""));
      listaAdminPrestamos.innerHTML = html;
      listaAdminPrestamos.querySelectorAll("button[data-prestamo-id]").forEach((b) => {
        b.addEventListener("click", () => devolverPrestamo(parseInt(b.dataset.prestamoId, 10)));
      });
    } catch (_) {
      listaAdminPrestamos.innerHTML = '<p class="empty">Error.</p>';
    }
  }

  adminSoloActivos.addEventListener("change", loadAdminPrestamos);

  // Init
  checkSession();
})();
