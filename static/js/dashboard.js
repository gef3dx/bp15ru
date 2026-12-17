(function () {
  "use strict";

  function csrfToken() {
    const input = document.querySelector("#csrf-holder input[name='csrfmiddlewaretoken']");
    if (input) return input.value;
    const meta = document.querySelector("meta[name='csrf-token']");
    return meta ? meta.getAttribute("content") : "";
  }

  async function postJson(url, payload) {
    const response = await fetch(url, {
      method: "POST",
      credentials: "same-origin",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": csrfToken(),
        "Accept": "application/json",
      },
      body: JSON.stringify(payload),
    });
    let data = null;
    try { data = await response.json(); } catch (err) { data = null; }
    if (!response.ok || !data || !data.ok) {
      const message = (data && (data.error || data.detail)) || "Не удалось сохранить порядок.";
      throw new Error(message);
    }
    return data;
  }

  function initSortable(container) {
    if (!container) return;
    const url = container.getAttribute("data-reorder-url");
    const payloadKind = container.getAttribute("data-reorder-kind") || "sections";
    if (!url) return;
    let dragged = null;

    function rows() {
      return Array.from(container.querySelectorAll("[data-drag-id]"));
    }

    function clearDropStyles() {
      rows().forEach((row) => row.classList.remove("drop-target"));
    }

    rows().forEach((row) => {
      row.setAttribute("draggable", "true");
      row.addEventListener("dragstart", (event) => {
        dragged = row;
        row.classList.add("dragging");
        event.dataTransfer.effectAllowed = "move";
        event.dataTransfer.setData("text/plain", row.getAttribute("data-drag-id"));
      });
      row.addEventListener("dragend", () => {
        row.classList.remove("dragging");
        clearDropStyles();
        dragged = null;
      });
      row.addEventListener("dragover", (event) => {
        if (!dragged || dragged === row) return;
        event.preventDefault();
        clearDropStyles();
        row.classList.add("drop-target");
        const rect = row.getBoundingClientRect();
        const after = event.clientY > rect.top + rect.height / 2;
        if (after) {
          row.parentNode.insertBefore(dragged, row.nextSibling);
        } else {
          row.parentNode.insertBefore(dragged, row);
        }
      });
      row.addEventListener("drop", async (event) => {
        event.preventDefault();
        clearDropStyles();
        const items = rows().map((item) => ({
          kind: item.getAttribute("data-kind") || "unique",
          id: item.getAttribute("data-drag-id"),
        }));
        const payload = payloadKind === "cards" || payloadKind === "pages" || payloadKind === "menu"
          ? { ids: items.map((item) => Number(item.id)) }
          : { items: items.map((item) => ({ kind: item.kind, id: Number(item.id) })) };
        try {
          await postJson(url, payload);
          window.location.reload();
        } catch (error) {
          window.alert(error.message);
          window.location.reload();
        }
      });
    });
  }

  function initConfirmations() {
    document.querySelectorAll("form[data-confirm]").forEach((form) => {
      form.addEventListener("submit", (event) => {
        if (!window.confirm(form.getAttribute("data-confirm"))) {
          event.preventDefault();
        }
      });
    });
  }

  function initCopyButtons() {
    document.querySelectorAll("[data-copy]").forEach((button) => {
      button.addEventListener("click", async () => {
        const value = button.getAttribute("data-copy");
        try {
          await navigator.clipboard.writeText(value);
          const old = button.textContent;
          button.textContent = "Скопировано";
          window.setTimeout(() => { button.textContent = old; }, 1400);
        } catch (error) {
          window.prompt("Скопируйте путь:", value);
        }
      });
    });
  }

  function initSearch() {
    document.querySelectorAll("[data-live-search]").forEach((input) => {
      const target = document.querySelector(input.getAttribute("data-live-search"));
      if (!target) return;
      input.addEventListener("input", () => {
        const query = input.value.trim().toLowerCase();
        target.querySelectorAll("[data-search-text]").forEach((item) => {
          const text = (item.getAttribute("data-search-text") || "").toLowerCase();
          item.style.display = !query || text.includes(query) ? "" : "none";
        });
      });
    });
  }

  function initBulkSelection() {
    document.querySelectorAll("[data-select-all]").forEach((master) => {
      const form = master.closest("form");
      if (!form) return;
      const boxes = () => Array.from(form.querySelectorAll('input[name="ids"]'));
      const submit = form.querySelector("[data-bulk-submit]");
      const sync = () => {
        const all = boxes();
        const checked = all.filter((box) => box.checked).length;
        master.checked = all.length > 0 && checked === all.length;
        master.indeterminate = checked > 0 && checked < all.length;
        if (submit) submit.disabled = checked === 0;
      };
      master.addEventListener("change", () => {
        boxes().forEach((box) => { box.checked = master.checked; });
        sync();
      });
      boxes().forEach((box) => box.addEventListener("change", sync));
      sync();
    });
  }

  function initMenus() {
    const menus = document.querySelectorAll("details.row-menu");
    if (!menus.length) return;
    menus.forEach((menu) => {
      menu.addEventListener("toggle", () => {
        if (!menu.open) return;
        menus.forEach((other) => {
          if (other !== menu) other.removeAttribute("open");
        });
      });
    });
    document.addEventListener("click", (event) => {
      menus.forEach((menu) => {
        if (menu.open && !menu.contains(event.target)) menu.removeAttribute("open");
      });
    });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape") menus.forEach((menu) => menu.removeAttribute("open"));
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll("[data-sortable]").forEach(initSortable);
    initConfirmations();
    initCopyButtons();
    initSearch();
    initBulkSelection();
    initMenus();
  });
})();
