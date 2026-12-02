(() => {
  "use strict";

  const $ = (sel) => document.querySelector(sel);
  const exprEl = $("#expr");
  const resultEl = $("#result");
  const errorEl = $("#error");
  const historyList = $("#history-list");
  const statusEl = $("#status");

  const HISTORY_KEY = "calcsci.history";
  const state = {
    angle: "deg",
    second: false,
    ans: null,
    justEvaluated: false,
    history: loadHistory(),
  };

  // ------------------------------------------------------------------ API
  async function apiCalculate(expression) {
    const res = await fetch("/api/calculate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ expression, angle_mode: state.angle, ans: state.ans }),
    });
    const data = await res.json();
    if (!res.ok) {
      const detail = Array.isArray(data.detail) ? data.detail[0]?.msg : data.detail;
      throw new Error(detail || "Error en el cálculo");
    }
    return data;
  }

  async function checkHealth() {
    try {
      const r = await fetch("/api/health");
      statusEl.className = "status " + (r.ok ? "ok" : "down");
    } catch {
      statusEl.className = "status down";
    }
  }

  // ------------------------------------------------------------ Display
  function insertText(text) {
    if (state.justEvaluated) {
      // Tras "=", un operador continúa desde Ans; cualquier otra cosa empieza de cero
      const continues = /^[+\-×÷^%!]/.test(text);
      exprEl.value = continues ? "ans" : "";
      state.justEvaluated = false;
    }
    const start = exprEl.selectionStart ?? exprEl.value.length;
    const end = exprEl.selectionEnd ?? exprEl.value.length;
    exprEl.value = exprEl.value.slice(0, start) + text + exprEl.value.slice(end);
    const pos = start + text.length;
    exprEl.setSelectionRange(pos, pos);
    onInput();
  }

  function backspace() {
    state.justEvaluated = false;
    const start = exprEl.selectionStart;
    const end = exprEl.selectionEnd;
    if (start !== end) {
      exprEl.value = exprEl.value.slice(0, start) + exprEl.value.slice(end);
      exprEl.setSelectionRange(start, start);
    } else if (start > 0) {
      // Borra funciones completas (p. ej. "sin(") de una vez
      const before = exprEl.value.slice(0, start);
      const m = before.match(/(asin|acos|atan|sinh|cosh|tanh|sin|cos|tan|log2|log|ln|exp|sqrt|cbrt|root|abs|ans|pi)\(?$/);
      const n = m ? m[0].length : 1;
      exprEl.value = before.slice(0, -n) + exprEl.value.slice(start);
      exprEl.setSelectionRange(start - n, start - n);
    }
    onInput();
  }

  function clearAll() {
    exprEl.value = "";
    resultEl.innerHTML = "&nbsp;";
    resultEl.classList.remove("is-final");
    errorEl.textContent = "";
    state.justEvaluated = false;
  }

  // Vista previa en vivo (debounce)
  let previewTimer;
  function onInput() {
    resultEl.classList.remove("is-final");
    errorEl.textContent = "";
    clearTimeout(previewTimer);
    const expr = exprEl.value.trim();
    if (!expr) { resultEl.innerHTML = "&nbsp;"; return; }
    previewTimer = setTimeout(async () => {
      try {
        const data = await apiCalculate(expr);
        if (exprEl.value.trim() === expr) resultEl.textContent = "= " + data.formatted;
      } catch {
        /* expresión incompleta: no mostramos error en la vista previa */
      }
    }, 220);
  }

  async function equals() {
    const expr = exprEl.value.trim();
    if (!expr) return;
    clearTimeout(previewTimer);
    try {
      const data = await apiCalculate(expr);
      resultEl.textContent = data.formatted;
      resultEl.classList.add("is-final");
      errorEl.textContent = "";
      state.ans = data.result;
      state.justEvaluated = true;
      addHistory(expr, data.formatted, data.result);
    } catch (err) {
      errorEl.textContent = err.message;
      resultEl.classList.remove("is-final");
      flash(exprEl);
    }
  }

  function flash(el) {
    el.animate(
      [{ transform: "translateX(0)" }, { transform: "translateX(-6px)" },
       { transform: "translateX(6px)" }, { transform: "translateX(0)" }],
      { duration: 220 }
    );
  }

  // ------------------------------------------------------------ Historial
  function loadHistory() {
    try { return JSON.parse(localStorage.getItem(HISTORY_KEY)) || []; }
    catch { return []; }
  }
  function saveHistory() {
    try { localStorage.setItem(HISTORY_KEY, JSON.stringify(state.history.slice(0, 50))); }
    catch { /* almacenamiento no disponible */ }
  }
  function addHistory(expr, formatted, value) {
    state.history.unshift({ expr, formatted, value, angle: state.angle });
    state.history = state.history.slice(0, 50);
    saveHistory();
    renderHistory();
  }
  function renderHistory() {
    historyList.innerHTML = "";
    if (!state.history.length) {
      historyList.innerHTML = '<li class="history__empty">Aún no hay cálculos</li>';
      return;
    }
    for (const h of state.history) {
      const li = document.createElement("li");
      li.className = "history__item";
      li.title = "Clic: reutilizar expresión · Doble clic: usar resultado";
      const e = document.createElement("div");
      e.className = "h-expr";
      e.textContent = `${h.expr}  [${h.angle.toUpperCase()}]`;
      const r = document.createElement("div");
      r.className = "h-res";
      r.textContent = h.formatted;
      li.append(e, r);
      li.addEventListener("click", () => {
        exprEl.value = h.expr;
        state.justEvaluated = false;
        exprEl.focus();
        onInput();
      });
      li.addEventListener("dblclick", () => {
        clearAll();
        insertText(h.formatted);
      });
      historyList.append(li);
    }
  }

  // ------------------------------------------------------------ Controles
  $("#keys").addEventListener("click", (ev) => {
    const btn = ev.target.closest(".k");
    if (!btn) return;
    const action = btn.dataset.action;
    if (action === "equals") return equals();
    if (action === "clear") return clearAll();
    if (action === "del") return backspace();
    const ins = state.second && btn.dataset.alt ? btn.dataset.alt : btn.dataset.ins;
    if (ins) insertText(ins);
    if (state.second && btn.dataset.alt) toggleSecond(false);
  });

  function toggleSecond(force) {
    state.second = typeof force === "boolean" ? force : !state.second;
    const b = $("#btn-2nd");
    b.setAttribute("aria-pressed", String(state.second));
    document.querySelectorAll(".k[data-alt]").forEach((k) => {
      if (!k.dataset.labelMain) k.dataset.labelMain = k.textContent;
      k.textContent = state.second ? k.dataset.labelAlt : k.dataset.labelMain;
      k.classList.toggle("is-alt", state.second);
    });
  }
  $("#btn-2nd").addEventListener("click", () => toggleSecond());

  document.querySelectorAll("[data-angle]").forEach((btn) =>
    btn.addEventListener("click", () => {
      state.angle = btn.dataset.angle;
      document.querySelectorAll("[data-angle]").forEach((b) =>
        b.classList.toggle("is-active", b === btn));
      onInput();
    })
  );

  $("#btn-clear-history").addEventListener("click", () => {
    state.history = [];
    saveHistory();
    renderHistory();
  });

  $("#btn-history").addEventListener("click", () => $("#history").classList.toggle("is-open"));

  exprEl.addEventListener("input", () => { state.justEvaluated = false; onInput(); });

  // Teclado físico
  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Enter" || ev.key === "=") { ev.preventDefault(); equals(); return; }
    if (ev.key === "Escape") { ev.preventDefault(); clearAll(); return; }
    if (document.activeElement !== exprEl) {
      if (ev.key === "Backspace") { ev.preventDefault(); backspace(); return; }
      const map = { "*": "×", "/": "÷" };
      if (/^[0-9+\-*/^().!%]$/.test(ev.key)) {
        ev.preventDefault();
        insertText(map[ev.key] || ev.key);
      }
    }
  });

  // Init
  renderHistory();
  checkHealth();
  setInterval(checkHealth, 30000);
  exprEl.focus();
})();
