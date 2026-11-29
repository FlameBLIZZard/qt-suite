/* QT Party: big screen. Lobby, intro cards, podium and the scoreboard live here;
   each mini-game draws its own screen in tv-games.js. */
"use strict";
const TV = { v: null, key: "", lastFx: null, info: null, crowdSig: null, sideSig: "", ticked: -1, ink: null };
const GICON = { scrawl: "✏️", fib: "🤥", zap: "⚡" };
const CROWN = `<svg class="crown" viewBox="0 0 40 26"><path d="M3 23 1 5l10 8 9-12 9 12 10-8-2 18z" fill="#ffc93d" stroke="#000" stroke-width="2.5" stroke-linejoin="round"/></svg>`;

const P = pid => (TV.v?.players || []).find(p => p.pid === pid);
const avOf = pid => AV.svg(P(pid)?.avatar);
const nameOf = pid => esc(P(pid)?.name || "?");
const modeTags = min => (min <= 1 ? ["solo", "duo", "3+"] : min === 2 ? ["duo", "3+"] : ["3+"]).map(t => `<span class="tag">${t}</span>`).join("");
const tbar = (t, extra = "") => t ? `<div class="tbar ${extra}" data-tend="${t.end}" data-ttot="${t.total}"><i></i></div>` : "";
const secs = t => t ? `<span class="secs" data-tsecs="${t.end}"></span>` : "";

async function cmd(op, extra) {
  Sfx.init();
  const r = await post("/api/tv", Object.assign({ op }, extra || {}));
  if (!r.ok && r.msg) toast(r.msg);
  return r;
}
function toast(msg) {
  let box = $(".qt-toasts");
  if (!box) { box = document.createElement("div"); box.className = "qt-toasts"; document.body.appendChild(box); }
  const t = document.createElement("div"); t.className = "qt-toast"; t.textContent = msg; box.appendChild(t);
  setTimeout(() => { t.classList.add("out"); setTimeout(() => t.remove(), 300); }, 3200);
}

async function loadInfo() {
  try { TV.info = await (await fetch("/api/info")).json(); } catch (e) { return; }
  if (TV.v && TV.v.phase === "lobby") drawLobby(TV.v, true);
}

/* ------------------------------------------------------------ render --------- */
function render(v) {
  const prev = TV.v;
  TV.v = v;
  if (!prev || prev.code !== v.code) loadInfo();
  $("#codeChip").textContent = v.code;
  const g = v.game;
  const key = v.phase === "game" ? `g:${g.id}:${g.phase}:${g.view?.turn ?? g.view?.round ?? ""}` : v.phase;
  const fresh = key !== TV.key;
  TV.key = key;
  if (v.phase === "lobby") drawLobby(v, fresh);
  else if (v.phase === "podium") { if (fresh) drawPodium(v); }
  else if (g.phase === "intro") { if (fresh) drawIntro(v); }
  else {
    const R = TVG[g.id];
    if (fresh) { $("#stage").innerHTML = `<div class="screen"></div>`; R.mount(v, $("#stage .screen")); }
    R.update(v, $("#stage .screen"));
  }
  drawBar(v);
  drawSide(v);
  handleFx(v);
}

function drawBar(v) {
  const g = v.game;
  const html = v.phase === "game"
    ? `<span class="gname" style="color:${g.color}">${esc(g.name)}</span>
       <button class="qt-btn" data-act="skip" title="Skip ahead (Space)">Next ›</button>
       <button class="qt-btn ghost" data-act="end" title="End this game now">End game</button>`
    : v.phase === "lobby" ? `<span class="qt-muted">${v.players.length ? `${v.players.length} in the party` : "Waiting for players"}</span>${v.players.length ? `<button class="qt-btn ghost" data-act="newparty" title="Remove everyone and make a new room code">New party</button>` : ""}` : "";
  if ($("#barMid").dataset.sig !== html) { $("#barMid").innerHTML = html; $("#barMid").dataset.sig = html; }
}

/* ------------------------------------------------------------ lobby ---------- */
function drawLobby(v, fresh) {
  const st = $("#stage");
  if (fresh || !$(".lobby", st)) {
    st.innerHTML = `<div class="screen lobby">
      <section class="qt-card joincard">
        <div class="qt-eyebrow">Join on your phone</div>
        <div class="qr" id="qr"></div>
        <div class="bigcode" id="bigcode"></div>
        <div class="url" id="joinUrl">…</div>
        <div class="ts" id="tsUrl"></div>
      </section>
      <section class="lobby-r">
        <div><h1 class="h1" id="lobbyTitle"></h1><p class="sub" id="lobbySub"></p></div>
        <div class="crowd" id="crowd"></div>
        <div class="games" id="games"></div>
        <div class="lobby-foot" id="foot"></div>
      </section></div>`;
    TV.crowdSig = null;
  }
  const info = TV.info;
  if (info) {
    const url = info.lan[0] || info.tailscale[0] || location.origin + "/j/" + v.code;
    if ($("#qr").dataset.url !== url) {
      const qr = qrcode(0, "M"); qr.addData(url); qr.make();
      $("#qr").innerHTML = qr.createSvgTag({ cellSize: 4, margin: 0, scalable: true });
      $("#qr").dataset.url = url;
    }
    $("#joinUrl").textContent = url.replace(/^http:\/\//, "");
    $("#tsUrl").textContent = info.tailscale.length && info.lan.length ? `Away from home? ${info.tailscale[0].replace(/^http:\/\//, "")} (Tailscale)` : "";
    const h = info.hall;
    $("#foot").innerHTML = h && h.games ? `<span>🏆 Hall of fame</span><div class="hall">${h.wins.map(([n, w]) => `<span><b>${esc(n)}</b> ${w} win${w > 1 ? "s" : ""}</span>`).join("")}${h.zap.length ? `<span>⚡ fastest <b>${esc(h.zap[0][0])}</b> ${h.zap[0][1]} ms</span>` : ""}</div>` : `<span>Phones and this PC need the same Wi-Fi (or Tailscale). Up to 8 players.</span>`;
  }
  $("#bigcode").innerHTML = [...v.code].map(c => `<i>${c}</i>`).join("");
  const n = v.players.filter(p => p.online).length;
  $("#lobbyTitle").textContent = n === 0 ? "Grab your phones!" : n === 1 ? "One player in. Solo works too!" : `${n} players ready`;
  $("#lobbySub").textContent = n === 0 ? "Scan the code, pick a name and a face." : v.vip ? `${P(v.vip)?.name || "The first player"} can start a game from their phone, or click one here.` : "";
  // crowd: rebuild only when people change, so their animations keep running
  const sig = v.players.map(p => [p.pid, p.name, p.online, JSON.stringify(p.avatar), p.pid === v.vip, p.total].join("|")).join(";");
  if (sig !== TV.crowdSig) {
    const old = new Set($$("#crowd .pl[data-pid]").map(e => e.dataset.pid));
    const tiles = v.players.map(p => `<div class="pl ${p.online ? "" : "away"}" data-pid="${p.pid}">
        ${p.pid === v.vip ? CROWN : ""}<div class="bob ${old.has(p.pid) || !TV.crowdSig && !fresh ? "" : "land"}">${AV.svg(p.avatar)}</div>
        <div class="nm">${esc(p.name)}</div><div class="sc">${p.online ? (p.total ? p.total + " pts" : "ready") : "away"}</div>
        <button class="qt-btn ghost kick" data-act="kick" data-pid="${p.pid}" title="Remove ${esc(p.name)}">✕</button></div>`);
    for (let i = v.players.length; i < Math.max(4, Math.min(8, v.players.length + 1)); i++) tiles.push(`<div class="pl empty"><div class="ghost"></div>open seat</div>`);
    $("#crowd").innerHTML = tiles.join("");
    TV.crowdSig = sig;
  }
  const gsig = JSON.stringify(v.catalog);
  if ($("#games").dataset.sig !== gsig) {
    $("#games").innerHTML = v.catalog.map(c => `<button class="gcard" style="--gc:${c.color}" data-act="start" data-game="${c.id}" ${c.ok ? "" : "disabled"} title="${c.ok ? "Start " + esc(c.name) : "Needs " + c.min + "+ players"}">
      <span class="gico">${GICON[c.id] || "🎲"}</span><b>${esc(c.name)}</b><p>${esc(c.tagline)}</p><div class="tags">${modeTags(c.min)}</div></button>`).join("");
    $("#games").dataset.sig = gsig;
  }
}

/* ------------------------------------------------------------ intro ---------- */
function drawIntro(v) {
  const g = v.game;
  $("#stage").innerHTML = `<div class="screen intro"><div class="card" style="--gc:${g.color}">
    <div class="qt-eyebrow" style="color:#16141a">Next up · ${g.pids.length === 1 ? "solo" : g.pids.length + " players"}</div>
    <h1 class="h1">${esc(g.name)}</h1><p class="sub" style="color:#16141a;font-weight:700">${esc(g.tagline)}</p>
    <ol>${g.how.map(h => `<li>${esc(h)}</li>`).join("")}</ol>
    <div class="row">${tbar(g.timer)}<button class="qt-btn" data-act="skip">Let's go!</button></div></div></div>`;
}

/* ------------------------------------------------------------ podium --------- */
function drawPodium(v) {
  const L = v.last;
  if (!L) return;
  const order = L.order;
  const step = (pid, k) => pid ? `<div class="step s${k}"><div class="land" style="width:100%;display:flex;justify-content:center">${avOf(pid)}</div><div class="nm">${nameOf(pid)}</div><div class="pts">${L.scores[pid] || 0} pts</div><div class="blk">${k}</div></div>` : `<div class="step s${k}"></div>`;
  const totals = [...v.players].sort((a, b) => b.total - a.total);
  const winners = L.winners.map(nameOf);
  $("#stage").innerHTML = `<div class="screen">
    <div class="ghead"><div><div class="qt-eyebrow">${esc(L.game.name)} · game over</div><h1 class="h1">${winners.length ? winners.join(" + ") + (winners.length > 1 ? " tie!" : " wins!") : "Nobody scored!"}</h1></div></div>
    <div class="podium">
      <div class="steps">${order.length === 1 ? step(order[0], 1) : step(order[1], 2) + step(order[0], 1) + step(order[2], 3)}</div>
      <div><div class="qt-eyebrow">Party totals · ${v.rounds} game${v.rounds > 1 ? "s" : ""} played</div>
        <div class="ptable">${totals.map((p, i) => `<div class="row" style="animation-delay:${1.6 + i * .08}s">${AV.svg(p.avatar)}<span class="nm">${esc(p.name)}</span><span class="g">+${L.scores[p.pid] || 0}</span><span class="t">${p.total}</span></div>`).join("")}</div>
        <div class="pbtns"><button class="qt-btn primary" data-act="start" data-game="${L.game.id}">Play ${esc(L.game.name)} again</button>
          <button class="qt-btn" data-act="lobby">Pick another game</button><button class="qt-btn ghost" data-act="reset">Reset scores</button></div>
      </div></div></div>`;
  setTimeout(() => { confetti(); Sfx.play("fanfare"); }, 1500);
}

/* ------------------------------------------------------------ scoreboard ----- */
function drawSide(v) {
  const side = $("#side");
  const on = v.phase === "game";
  side.classList.toggle("on", on);
  if (!on) return;
  const g = v.game, doneSet = new Set(TVG[g.id]?.doneList?.(v) || []);
  const rows = g.pids.filter(P).map(pid => ({ pid, sc: g.scores[pid] || 0 })).sort((a, b) => b.sc - a.sc);
  const sig = rows.map(r => r.pid + r.sc + doneSet.has(r.pid) + P(r.pid).online).join();
  if (sig === TV.sideSig) return;
  TV.sideSig = sig;
  const pos = {};
  $$(".sb li", side).forEach(li => { pos[li.dataset.pid] = li.getBoundingClientRect().top; });
  side.innerHTML = `<h3>This game</h3><ul class="sb">${rows.map((r, i) => `<li data-pid="${r.pid}" class="${doneSet.has(r.pid) ? "done" : ""} ${P(r.pid).online ? "" : "away"} ${i === 0 && r.sc > 0 ? "lead" : ""}">${avOf(r.pid)}<span class="nm">${nameOf(r.pid)}</span><span class="sc">${r.sc}</span></li>`).join("")}</ul>`;
  // slide rows from where they were (FLIP)
  $$(".sb li", side).forEach(li => {
    const was = pos[li.dataset.pid];
    if (was == null) return;
    const dy = was - li.getBoundingClientRect().top;
    if (dy) { li.style.transition = "none"; li.style.transform = `translateY(${dy}px)`; requestAnimationFrame(() => { li.style.transition = ""; li.style.transform = ""; }); }
  });
}

/* ------------------------------------------------------------ effects -------- */
function handleFx(v) {
  const list = v.fx || [];
  if (TV.lastFx === null) { TV.lastFx = list.length ? list.at(-1).id : 0; return; }
  for (const f of list) {
    if (f.id <= TV.lastFx) continue;
    TV.lastFx = f.id;
    const el = f.pid && (document.querySelector(`.sb li[data-pid="${f.pid}"]`) || document.querySelector(`.pl[data-pid="${f.pid}"]`));
    switch (f.kind) {
      case "join": Sfx.play("join"); break;
      case "leave": Sfx.play("leave"); break;
      case "start": Sfx.play("start"); break;
      case "points":
        if (el) { const s = document.createElement("span"); s.className = "pts-pop" + (f.pts < 0 ? " neg" : ""); s.textContent = (f.pts > 0 ? "+" : "") + f.pts; el.appendChild(s); setTimeout(() => s.remove(), 1500); el.classList.remove("squish"); void el.offsetWidth; el.classList.add("squish"); }
        break;
      case "correct": Sfx.play("correct"); break;
      case "close": Sfx.play("close"); break;
      case "zapped": Sfx.play("wrong"); el && (el.classList.remove("shake"), void el.offsetWidth, el.classList.add("shake")); break;
      case "zap": Sfx.play("zap"); break;
      case "card": Sfx.play(f.truth ? "truth" : "card"); break;
      case "locked": case "restyle": Sfx.play("pop"); el && el.classList.add("squish"); break;
      case "hint": Sfx.play("hint"); break;
      case "reveal": Sfx.play(f.got ? "correct" : "wrong"); break;
      case "emote":
        if (el) { const b = document.createElement("span"); b.className = "bubble"; b.textContent = f.e; el.appendChild(b); setTimeout(() => b.remove(), 2300); Sfx.play("pop"); }
        break;
    }
  }
}

/* timers: one animation loop drives every bar and countdown on screen */
function frame() {
  for (const el of $$("[data-tend]")) {
    const left = Math.max(0, +el.dataset.tend - Clock.now()), tot = +el.dataset.ttot || 1;
    el.firstElementChild.style.transform = `scaleX(${left / tot})`;
    el.classList.toggle("low", left < 5 && tot > 8);
  }
  for (const el of $$("[data-tsecs]")) {
    const left = Math.ceil(Math.max(0, +el.dataset.tsecs - Clock.now()));
    if (el.textContent !== String(left)) {
      el.textContent = left;
      if (left <= 5 && left > 0 && TV.ticked !== left + el.dataset.tsecs) { TV.ticked = left + el.dataset.tsecs; Sfx.play("tick"); }
    }
  }
  TVG.frame && TVG.frame();
  requestAnimationFrame(frame);
}

/* ------------------------------------------------------------ input ---------- */
document.addEventListener("click", e => {
  Sfx.init();
  const b = e.target.closest("[data-act]");
  if (!b) return;
  const a = b.dataset.act;
  if (a === "start") cmd("start", { game: b.dataset.game });
  else if (a === "kick") cmd("kick", { pid: b.dataset.pid });
  else if (["skip", "end", "lobby", "reset", "newparty"].includes(a)) cmd(a);
});
document.addEventListener("keydown", e => {
  if (e.target.matches("input, textarea")) return;
  if (e.key === "f" || e.key === "F") toggleFull();
  else if (e.key === "m" || e.key === "M") setMute(!Sfx.on);
  else if (e.key === " " && TV.v?.phase === "game") { e.preventDefault(); cmd("skip"); }
});
function toggleFull() { document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen().catch(() => {}); }
function setMute(off) {
  Sfx.on = off; localStorage.setItem("qtp-sound", off ? "1" : "0");
  $("#mute").innerHTML = off ? `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9h4l5-4v14l-5-4H4z"/><path d="M17 9a4 4 0 0 1 0 6M19.5 6.5a8 8 0 0 1 0 11"/></svg>` : `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M4 9h4l5-4v14l-5-4H4z"/><path d="M17 9l5 6M22 9l-5 6"/></svg>`;
}
$("#full").onclick = toggleFull;
$("#mute").onclick = () => { Sfx.init(); setMute(!Sfx.on); };
setMute(localStorage.getItem("qtp-sound") !== "0");
document.addEventListener("pointerdown", () => Sfx.init(), { once: true });
addEventListener("resize", () => TVG.resize && TVG.resize());

liveStream("/api/stream?tv=1", {
  state: render,
  ink: m => TVG.ink && TVG.ink(m),
  status: ok => { $("#conn").hidden = ok; },
});
requestAnimationFrame(frame);
setInterval(() => { if (TV.v?.phase === "lobby") loadInfo(); }, 30000);
