"use strict";
/* QT Suite loop-40 layer (Dec 2026): one "What's new" card for this release, squashy switches, bumping hero numbers,
   phone tab-strip edge. Loaded last. Seen state: localStorage qt-new-v8. */
(() => {
  const RM = matchMedia("(prefers-reduced-motion: reduce)");
  const lsGet = (k, d) => { try { const v = localStorage.getItem(k); return v == null ? d : JSON.parse(v); } catch (_) { return d; } };
  const lsSet = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch (_) {} };
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const OLD = ["qt-new-v4", "qt-new-v5", "qt-new-v6", "qt-new-v7"];
  const KEY = "qt-new-v8";

  /* ---------- What's new: one card. Older layers each had their own card on a timer, and they replaced each
     other on screen (the card popped in up to four times and the page jumped). While this one is unseen, the
     older ones count as seen, so only this card shows. ---------- */
  const go = id => () => { const t = document.getElementById(id); if (!t) return; t.scrollIntoView({ behavior: RM.matches ? "auto" : "smooth", block: "center" }); t.classList.remove("l40-ping"); void t.offsetWidth; t.classList.add("l40-ping"); };
  const NEW = [   // 30-round loop, Dec 2026
    ["🎮", "Game mode", "While a full-screen game runs, pop-ups wait, Toolkit hotkeys let go and background jobs pause. Beam, Sunshine and Remote keep running.", go("gamemode")],
    ["📡", "Who's connected", "A Remote access card shows the laptop and phone ways in, who is on right now, and starts anything that's off.", go("reach")],
    ["📲", "Send to PC from any app", "Beam 1.9 on the phone: share anything to 'Send to PC', or tap the Quick Settings tile to send your last screenshot.", null],
    ["⚡", "VOLT to phone", "A finished download has a phone button that hands it straight to Beam.", () => show("volt")],
    ["♻", "Back after a restart", "Start-with-hub tools that fail to come up right after Windows starts get two more tries.", null],
    ["📈", "Kharcha month pace", "Kharcha 1.4.1 draws where the month lands at today's rate, next to your budget.", null],
  ];
  if (!lsGet(KEY, false)) OLD.forEach(k => lsSet(k, true));

  function whatsNew(force) {
    if (!force && lsGet(KEY, false)) return;
    const hero = document.querySelector(".hero"); if (!hero) return;
    document.querySelectorAll(".wn").forEach(w => w.remove());
    const c = document.createElement("section");
    c.className = "wn qt-card l40-wn"; c.setAttribute("aria-label", "What's new");
    c.innerHTML = `<div class="wn-head"><span class="wn-tag">NEW</span><h2 class="qt-display">What's new</h2><button class="qt-btn ghost icon" data-l40="x" aria-label="Got it" title="Got it">✕</button></div>
      <div class="wn-grid">${NEW.map(([ic, t, d, f, sh], i) => `<button class="wn-item" data-l40="${i}" style="--i:${i}" ${f ? "" : 'data-static="1"'}><i${sh ? ' class="l40-shield"' : ""}>${ic}</i><b>${esc(t)}</b><small>${esc(d)}</small>${f ? "<em>Show me →</em>" : ""}</button>`).join("")}</div>`;
    hero.after(c);
    c.addEventListener("click", e => {
      const b = e.target.closest("[data-l40]"); if (!b) return;
      if (b.dataset.l40 === "x") {
        [...OLD, KEY].forEach(k => lsSet(k, true));
        const a = RM.matches || !c.animate ? null : c.animate([{ transform: "none", opacity: 1, height: c.offsetHeight + "px" },
          { transform: "scale(.96) translateY(-10px) rotate(-.6deg)", opacity: 0, height: "0px", marginBottom: "-22px" }], { duration: 380, easing: "cubic-bezier(.5,0,.75,0)", fill: "forwards" });
        return a ? a.finished.then(() => c.remove(), () => c.remove()) : c.remove();
      }
      const f = NEW[+b.dataset.l40][3]; if (f) f();
    });
  }
  window.qtWhatsNew7 = whatsNew;
  const prevPal = window.qtPalExtra;
  // one entry instead of four, and only when the search is about updates (a "fixed" entry used to sit on top of every search)
  const WN_WORDS = "new whats changelog latest fixes polish security update";
  window.qtPalExtra = q => {
    const out = (prevPal ? prevPal(q) : []).filter(x => !/^What.s new/.test(x.label || ""));
    const words = String(q || "").toLowerCase().trim().split(/\s+/).filter(Boolean);
    if (words.length && words.every(w => WN_WORDS.split(" ").some(k => k.startsWith(w) || w.startsWith(k))))
      out.push({ label: "What's new in this update", words: WN_WORDS, glyph: "✨", fixed: 30, run: () => { show("home"); setTimeout(() => whatsNew(true), 200); } });
    return out;
  };
  // brand-new people get the welcome instead (guide.js); everyone else sees the card once, after the older timers
  fetch("/api/guide/state").then(r => r.json()).catch(() => ({ onboarded: true })).then(g => {
    if (g && (g.fresh || g.onboarded === false)) { lsSet(KEY, true); return; }
    setTimeout(() => {
      if (typeof current !== "undefined" && current === "home" && !document.querySelector(".gw-wrap")) whatsNew();
    }, 1500);
  });

  /* ---------- switches land with a squash ---------- */
  document.addEventListener("click", e => {
    const s = e.target.closest && e.target.closest(".qt-switch"); if (!s || RM.matches) return;
    s.classList.remove("l40-flip"); void s.offsetWidth; s.classList.add("l40-flip");
    s.addEventListener("animationend", () => s.classList.remove("l40-flip"), { once: true });
  }, true);

  /* ---------- hero numbers bump when they change ---------- */
  const hs = document.getElementById("hero-stats");
  if (hs) {
    let last = null;
    new MutationObserver(() => {
      const now = [...hs.querySelectorAll("b[data-n]")].map(b => b.dataset.n);
      if (last && now.length === last.length) hs.querySelectorAll("b[data-n]").forEach((b, i) => {
        if (now[i] !== last[i] && !RM.matches) setTimeout(() => { b.classList.remove("l40-bump"); void b.offsetWidth; b.classList.add("l40-bump"); }, 450);
      });
      last = now;
    }).observe(hs, { childList: true, subtree: true });
  }

  /* ---------- phone tab strip: drop the edge fade once you reach the end (or when nothing overflows) ---------- */
  const strip = document.getElementById("nav");
  if (strip) {
    const edge = () => strip.classList.toggle("l40-end", strip.scrollLeft + strip.clientWidth >= strip.scrollWidth - 4);
    strip.addEventListener("scroll", edge, { passive: true });
    addEventListener("resize", edge);
    new MutationObserver(edge).observe(strip, { childList: true });
    setTimeout(edge, 600);
  }
})();
