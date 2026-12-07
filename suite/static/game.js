"use strict";
/* QT Suite 30-round layer: Game mode card + switch (suite\gamemode.py). Loaded after reach.js.
   Auto turns on by itself while a full-screen game runs; On / Off are by hand. While on, hub toasts wait too. */
(() => {
  const RM = matchMedia("(prefers-reduced-motion: reduce)");
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const home = document.getElementById("view-home");
  if (!home) return;
  const card = document.createElement("section");
  card.className = "gm qt-card"; card.id = "gamemode"; card.setAttribute("aria-label", "Game mode");
  card.innerHTML = `<div class="gm-ic" aria-hidden="true"><svg viewBox="0 0 48 32" width="44" height="30"><path d="M12 4h24a10 10 0 0 1 9.6 12.8l-2.6 9A6 6 0 0 1 33 27l-4-5H19l-4 5a6 6 0 0 1-10-1.2l-2.6-9A10 10 0 0 1 12 4z" fill="currentColor" stroke="#000" stroke-width="2.5" stroke-linejoin="round"/><path d="M13 11v8M9 15h8" stroke="#000" stroke-width="3" stroke-linecap="round"/><circle class="gm-b1" cx="33" cy="12.5" r="2.6" fill="#000"/><circle class="gm-b2" cx="38" cy="17.5" r="2.6" fill="#000"/></svg></div>
    <div class="gm-txt"><b class="qt-display">Game mode</b><small class="gm-sum qt-muted"></small></div>
    <div class="gm-seg" role="radiogroup" aria-label="Game mode">${["auto", "on", "off"].map(m => `<button role="radio" data-m="${m}" aria-checked="false">${m === "auto" ? "Auto" : m === "on" ? "On" : "Off"}</button>`).join("")}<i class="gm-thumb" aria-hidden="true"></i></div>`;
  const rx = document.getElementById("reach");
  (rx || document.getElementById("tiles")).after(card);
  let st = null, timer = 0;
  function paint(s) {
    const was = st && st.active;
    st = s;
    card.dataset.on = s.active ? "1" : "";
    card.querySelectorAll(".gm-seg button").forEach((b, i) => { const on = b.dataset.m === s.mode; b.setAttribute("aria-checked", String(on)); if (on) card.style.setProperty("--gm-i", i); });
    card.querySelector(".gm-sum").textContent = s.active
      ? `On${s.app && !/hand/.test(s.app) ? " for " + s.app.replace(/\.exe$/i, "") : ""}: pop-ups and hotkeys wait, Beam, Sunshine and QT Remote keep running${s.held ? ` · ${s.held} waiting` : ""}`
      : s.mode === "auto" ? "Turns on by itself when a full-screen game starts" : s.mode === "off" ? "Off: QT never steps aside" : "On";
    if (was !== undefined && was !== s.active && !RM.matches) { card.classList.remove("gm-flip"); void card.offsetWidth; card.classList.add("gm-flip"); }
    document.documentElement.classList.toggle("qt-gaming", !!s.active);
  }
  async function load() { try { const r = await fetch("/api/game", { cache: "no-store" }); if (r.ok) paint(await r.json()); } catch (_) {} }
  async function set(m) {
    try { const r = await fetch("/api/game", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ mode: m }) }); if (r.ok) paint(await r.json()); } catch (_) {}
  }
  card.addEventListener("click", e => { const b = e.target.closest("[data-m]"); if (b) set(b.dataset.m); });
  card.querySelector(".gm-seg").addEventListener("keydown", e => {
    if (!/Arrow(Left|Right)/.test(e.key) || !st) return;
    const ms = ["auto", "on", "off"], i = (ms.indexOf(st.mode) + (e.key === "ArrowRight" ? 1 : 2)) % 3;
    set(ms[i]).then(() => card.querySelector(`[data-m="${ms[i]}"]`).focus()); e.preventDefault();
  });
  // hub toasts wait while gaming (the tray holds its balloons the same way)
  const t0 = window.qtToast;
  if (t0) window.qtToast = (m, o) => (st && st.active && !(o && o.force)) ? null : t0(m, o);
  const prev = window.qtPalExtra;
  window.qtPalExtra = q => {
    const out = prev ? prev(q) : [];
    if (q && /^(gam|play|game)/.test(q)) ["auto", "on", "off"].forEach(m => out.push({ label: `Game mode: ${m === "auto" ? "Auto" : m === "on" ? "On now" : "Off"}`, words: "game mode gaming play focus quiet " + m, glyph: "🎮", run: () => set(m) }));
    return out;
  };
  const tick = () => { clearTimeout(timer); load().finally(() => { timer = setTimeout(tick, document.hidden ? 30000 : 6000); }); };
  document.addEventListener("visibilitychange", () => { if (!document.hidden) tick(); });
  window.qtGame = { load, set, get: () => st };
  tick();
})();
