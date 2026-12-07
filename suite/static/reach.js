"use strict";
/* QT Suite 30-round layer (Dec 2026), loaded last.
   R1 "Remote access" card on Home: is the PC ready for the laptop (Tailscale, Remote Desktop, Moonlight, QT Remote, Beam),
      which devices are on the tailnet, one-click start for Beam / QT Remote.
   R2 Who's connected: live sessions on those services, and a toast when a device connects or leaves.
   Data: GET /api/reach/status (suite\reach.py). Folded state: localStorage qt-reach-fold. */
(() => {
  const RM = matchMedia("(prefers-reduced-motion: reduce)");
  const lsGet = (k, d) => { try { const v = localStorage.getItem(k); return v == null ? d : JSON.parse(v); } catch (_) { return d; } };
  const lsSet = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch (_) {} };
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const toast = (m, o) => (window.qtToast ? window.qtToast(m, o) : console.log(m));
  const home = document.getElementById("view-home");
  if (!home) return;
  const GLYPH = { rdp: "🖥", sunshine: "🎮", remote: "🛰", beam: "📡" };
  const OSI = { windows: "💻", android: "📱", ios: "📱", macOS: "💻", linux: "🐧" };

  const card = document.createElement("section");
  card.className = "rx qt-card"; card.id = "reach"; card.hidden = true; card.setAttribute("aria-label", "Remote access");
  card.innerHTML = `<header class="rx-head"><button class="rx-fold" aria-expanded="true" title="Fold"><span class="rx-beacon" aria-hidden="true"><i></i></span>
      <span><b class="qt-display">Remote access</b><small class="rx-sum qt-muted">Checking…</small></span></button>
      <button class="qt-btn ghost icon rx-re" title="Check again" aria-label="Check again">↻</button></header>
    <div class="rx-body"><div class="rx-svc"></div><div class="rx-live" aria-live="polite"></div><div class="rx-dev"></div></div>`;
  const anchor = document.getElementById("todo") || document.getElementById("tiles");
  (anchor && anchor.parentElement === home ? anchor : home.querySelector(".hint") || home.lastElementChild).after(card);

  let last = null, prevSess = null, busy = false, timer = 0;
  const fold = v => { card.classList.toggle("folded", v); card.querySelector(".rx-fold").setAttribute("aria-expanded", String(!v)); lsSet("qt-reach-fold", v); };
  fold(lsGet("qt-reach-fold", false));

  function ago(iso) {
    if (!iso) return "";
    const s = (Date.now() - Date.parse(iso)) / 1000;
    if (!(s >= 0)) return "";
    return s < 90 ? "just now" : s < 5400 ? Math.round(s / 60) + " min ago" : s < 129600 ? Math.round(s / 3600) + " h ago" : Math.round(s / 86400) + " days ago";
  }

  function paint(d) {
    const ts = d.tailscale || {};
    card.hidden = !ts.installed;
    if (!ts.installed) return;
    const down = (d.services || []).filter(s => !s.up);
    const state = !ts.online ? "bad" : down.some(s => s.id === "rdp" || s.id === "sunshine") ? "warn" : "ok";
    card.dataset.state = state;
    const nSess = (d.sessions || []).length;
    card.querySelector(".rx-sum").textContent = !ts.online ? "Tailscale is off, so the laptop can't reach this PC"
      : state === "warn" ? "Some remote services are down" : nSess ? `${nSess} live connection${nSess > 1 ? "s" : ""}` : d.laptop ? `${d.laptop} is online, all set` : "Ready for your laptop";
    const svc = card.querySelector(".rx-svc");
    const sig = JSON.stringify(d.services) + ts.ip;
    if (svc.dataset.sig !== sig) {
      svc.dataset.sig = sig;
      svc.innerHTML = `<span class="rx-pill ${ts.online ? "up" : "down"}" style="--i:0" title="${esc(ts.name)}"><i></i>🔒 Tailscale <code>${esc(ts.ip || "off")}</code></span>` +
        (d.services || []).map((s, i) => `<span class="rx-pill ${s.up ? "up" : "down"}" style="--i:${i + 1}"><i></i>${GLYPH[s.id] || "•"} ${esc(s.name)}${!s.up && (s.id === "beam" || s.id === "remote") ? ` <button class="qt-btn sm" data-start="${s.id}">Start</button>` : ""}</span>`).join("");
    }
    // sessions are keyed: a new one pops in, one that ends shrinks out, the rest stay still (no re-animating every poll)
    const live = card.querySelector(".rx-live");
    const want = new Map((d.sessions || []).map(s => [s.service + "|" + s.from + "|" + s.label, s]));
    [...live.children].forEach(el => { if (!want.has(el.dataset.k) && !el.classList.contains("rx-out")) { el.classList.add("rx-out"); setTimeout(() => el.remove(), 420); } });
    const have = new Set([...live.children].filter(el => !el.classList.contains("rx-out")).map(el => el.dataset.k));
    let n = 0;
    want.forEach((s, k) => {
      if (have.has(k)) return;
      const el = document.createElement("span"); el.className = "rx-sess"; el.dataset.k = k; el.style.setProperty("--i", n++);
      el.innerHTML = `<i class="rx-wave" aria-hidden="true"></i>${GLYPH[s.service] || "•"} <b>${esc(s.from)}</b> on ${esc(s.label)}${s.tailnet ? "" : ' <em title="Not through Tailscale">LAN</em>'}`;
      live.append(el);
    });
    if (nSess) live.hidden = false; else setTimeout(() => { if (!live.querySelector(".rx-sess:not(.rx-out)")) live.hidden = true; }, 430);
    const dev = card.querySelector(".rx-dev");
    const dh = (ts.devices || []).slice(0, 8).map((v, i) => `<span class="rx-d ${v.online ? "on" : ""}" style="--i:${i}" title="${esc(v.ip)}">${OSI[v.os] || "🔹"} ${esc(v.name)}<small>${v.online ? "online" : esc(ago(v.seen) || "offline")}</small></span>`).join("");
    if (dev.dataset.h !== dh) { dev.dataset.h = dh; dev.innerHTML = dh; }
  }

  function diffSessions(d) {
    const key = s => s.service + "|" + s.ip;
    const now = new Map((d.sessions || []).map(s => [key(s), s]));
    if (prevSess) {
      for (const [k, s] of now) if (!prevSess.has(k) && s.service !== "beam") toast(`${s.from} connected to ${s.label}`, { icon: GLYPH[s.service] || "🔌", action: ["Show", () => { window.show && show("home"); card.scrollIntoView({ behavior: RM.matches ? "auto" : "smooth", block: "center" }); }] });
      for (const [k, s] of prevSess) if (!now.has(k) && s.service !== "beam") toast(`${s.from} left ${s.label}`, { icon: "👋" });
    }
    prevSess = now;
  }

  async function load(force) {
    if (busy) return;
    busy = true; card.classList.add("rx-busy");
    try {
      const r = await fetch("/api/reach/status" + (force ? "?force=1" : ""), { cache: "no-store" });
      if (r.ok) { last = await r.json(); paint(last); diffSessions(last); }
    } catch (_) { /* hub restarting */ }
    busy = false; card.classList.remove("rx-busy");
  }
  function tick() {
    clearTimeout(timer);
    // sessions are worth knowing about even when Home isn't showing: slow poll in the background
    const onHome = document.body.dataset.tool === "home" && !document.hidden;
    load(false).finally(() => { timer = setTimeout(tick, onHome ? 8000 : 30000); });
  }

  card.addEventListener("click", async e => {
    const b = e.target.closest("button"); if (!b) return;
    if (b.classList.contains("rx-fold")) return fold(!card.classList.contains("folded"));
    if (b.classList.contains("rx-re")) { b.classList.remove("rx-spin"); void b.offsetWidth; b.classList.add("rx-spin"); return load(true); }
    if (b.dataset.start) {
      b.disabled = true; b.textContent = "Starting…";
      try {
        const r = await fetch("/api/reach/start", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ id: b.dataset.start }) });
        toast(r.ok ? "Started. The laptop can reach it in a moment." : "Couldn't start it", { bad: !r.ok });
      } catch (_) { toast("Couldn't start it", { bad: true }); }
      setTimeout(() => load(true), 2500);
    }
  });
  document.addEventListener("qt-show", e => { if (e.detail === "home") tick(); });
  document.addEventListener("visibilitychange", () => { if (!document.hidden && document.body.dataset.tool === "home") tick(); });

  // Ctrl+K: "remote", "laptop", "tailscale"
  const prev = window.qtPalExtra;
  window.qtPalExtra = q => {
    const out = prev ? prev(q) : [];
    if (q && /^(rem|lap|tail|moon|sun|rdp|who|conn)/.test(q)) out.push({ label: "Remote access: who's connected", words: "remote access laptop tailscale moonlight sunshine rdp who connected", glyph: "🛰", run: () => { show("home"); fold(false); load(true); setTimeout(() => card.scrollIntoView({ behavior: RM.matches ? "auto" : "smooth", block: "center" }), 120); } });
    return out;
  };
  window.qtReach = { load, get: () => last };
  tick();
})();
