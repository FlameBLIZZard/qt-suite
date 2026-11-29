/* QT Party: phone controller. Join screen, lobby, podium; each mini-game's
   controls live in pad-games.js. */
"use strict";
const ME = {
  token: localStorage.getItem("qtp-token") || "",
  name: localStorage.getItem("qtp-name") || "",
  avatar: JSON.parse(localStorage.getItem("qtp-avatar") || "null") || AV.random(),
  code: (location.pathname.match(/^\/j\/([A-Za-z]{4})/) || [])[1] || new URLSearchParams(location.search).get("r") || localStorage.getItem("qtp-code") || "",
};
const PAD = { v: null, key: "", stream: null, lastFx: null };
const buzz = ms => { try { navigator.vibrate && navigator.vibrate(ms); } catch (e) { /* no vibration */ } };
const GICON = { scrawl: "✏️", fib: "🤥", zap: "⚡" };
const ptbar = t => t ? `<div class="strip"><div class="tbar" data-tend="${t.end}" data-ttot="${t.total}"><i></i></div><span class="s" data-tsecs="${t.end}"></span></div>` : "";
const pname = pid => esc((PAD.v?.players || []).find(p => p.pid === pid)?.name || "?");

function send(data) {
  return post("/api/input", Object.assign({ token: ME.token }, data)).then(r => { if (r.gone) showJoin("You were removed from the party. Join again?"); return r; });
}

/* ------------------------------------------------------------ join ----------- */
function builderHTML() {
  return `<div class="qt-card builder">
    <button class="qt-btn arr" data-cyc="shape" data-d="-1">‹</button><div class="prev" id="avPrev"></div><button class="qt-btn arr" data-cyc="shape" data-d="1">›</button>
    <button class="qt-btn arr" data-cyc="eyes" data-d="-1">‹</button><button class="qt-btn arr" data-cyc="eyes" data-d="1">›</button>
    <button class="qt-btn arr" data-cyc="mouth" data-d="-1">‹</button><button class="qt-btn arr" data-cyc="mouth" data-d="1">›</button>
    <div class="cap"><div class="swatches" id="swatches"></div></div>
    <div class="cap"><button class="qt-btn" id="dice">🎲 Surprise me</button></div></div>`;
}
function paintBuilder() {
  $("#avPrev").innerHTML = AV.svg(ME.avatar, "bob");
  const taken = new Set((PAD.v?.players || []).filter(p => p.pid !== PAD.v?.me?.pid).map(p => p.avatar.color));
  $("#swatches").innerHTML = AV.COLORS.map(c => `<button style="background:${c}" data-col="${c}" class="${c === ME.avatar.color ? "on" : ""} ${taken.has(c) ? "taken" : ""}" aria-label="colour"></button>`).join("");
}
function wireBuilder(onChange) {
  const app = $("#app");
  app.onclick = e => {
    const c = e.target.closest("[data-cyc]"), s = e.target.closest("[data-col]");
    if (c) {
      const k = c.dataset.cyc, list = AV[{ shape: "SHAPES", eyes: "EYES", mouth: "MOUTHS" }[k]];
      ME.avatar[k] = list[(list.indexOf(ME.avatar[k]) + +c.dataset.d + list.length) % list.length];
    } else if (s) ME.avatar.color = s.dataset.col;
    else if (e.target.closest("#dice")) ME.avatar = AV.random();
    else return;
    buzz(8);
    localStorage.setItem("qtp-avatar", JSON.stringify(ME.avatar));
    paintBuilder();
    $("#avPrev .av").classList.add("squish");
    onChange && onChange();
  };
}
function showJoin(msg) {
  PAD.stream && PAD.stream.close();
  PAD.stream = null; PAD.v = null; PAD.key = "";
  ME.token = ""; localStorage.removeItem("qtp-token");
  $("#top").hidden = true; $("#emotes").hidden = true;
  $("#app").innerHTML = `<div class="view">
    <div class="brand"><svg viewBox="0 0 100 100"><rect x="10" y="10" width="86" height="86" rx="22" fill="#000"/><rect x="4" y="4" width="86" height="86" rx="22" fill="var(--qt-accent)" stroke="#000" stroke-width="5"/><g fill="#16141a"><circle cx="34" cy="40" r="8"/><circle cx="60" cy="40" r="8"/></g><path d="M28 58q19 18 38 0" fill="none" stroke="#16141a" stroke-width="8" stroke-linecap="round"/></svg><b>QT <span>Party</span></b></div>
    <div><label class="lbl" for="code">Room code (on the TV)</label><input class="qt-input codein" id="code" maxlength="4" autocomplete="off" autocapitalize="characters" value="${esc(ME.code.toUpperCase())}"></div>
    <div><label class="lbl" for="nm">Your name</label><input class="qt-input" id="nm" maxlength="12" autocomplete="nickname" placeholder="e.g. Captain Toast" value="${esc(ME.name)}"></div>
    <div><label class="lbl">Your face</label>${builderHTML()}</div>
    <p class="err" id="err">${esc(msg || "")}</p>
    <button class="qt-btn primary huge" id="go">Join the party!</button></div>`;
  paintBuilder();
  wireBuilder();
  $("#go").onclick = doJoin;
  $("#nm").onkeydown = e => { if (e.key === "Enter") doJoin(); };
  if (!ME.code) $("#code").focus(); else if (!ME.name) $("#nm").focus();
}
async function doJoin() {
  const code = $("#code").value.trim().toUpperCase(), name = $("#nm").value.trim();
  const err = m => { const e = $("#err"); e.textContent = m; e.classList.remove("shake"); void e.offsetWidth; e.classList.add("shake"); buzz([30, 40, 30]); };
  if (code.length !== 4) return err("The room code has 4 letters.");
  if (!name) return err("Type your name.");
  $("#go").disabled = true;
  let r;
  try { r = await post("/api/join", { room: code, name, avatar: ME.avatar }); } catch (e) { r = { ok: false, msg: "Can't reach the party PC. Same Wi-Fi?" }; }
  $("#go").disabled = false;
  if (!r.ok) return err(r.msg || "Couldn't join.");
  ME.token = r.token; ME.code = r.code; ME.name = name;
  localStorage.setItem("qtp-token", r.token); localStorage.setItem("qtp-code", r.code); localStorage.setItem("qtp-name", name);
  buzz([20, 40, 60]);
  if (history.replaceState) history.replaceState(null, "", "/j/" + r.code);
  connect();
}

/* ------------------------------------------------------------ live ----------- */
function connect() {
  $("#app").innerHTML = `<div class="view center"><p class="mid">Connecting…</p></div>`;
  PAD.stream = liveStream("/api/stream?token=" + encodeURIComponent(ME.token), {
    state: render,
    ink: m => PG.scrawl.ink && PG.scrawl.ink(m),
    gone: () => showJoin(PAD.v ? "You left the party. Join again?" : ""),
    status: ok => { $("#dot").className = "qt-dot " + (ok ? "on" : "bad"); },
  });
}

function render(v) {
  if (v.gone) return showJoin("That party has ended. Use the new code on the TV.");
  const prevTotal = PAD.v?.me?.total;
  PAD.v = v;
  $("#top").hidden = false;
  const meSig = JSON.stringify([v.me.avatar, v.me.name, v.me.total, v.is_vip]);
  if ($("#meBox").dataset.sig !== meSig) {
    $("#meBox").innerHTML = `${AV.svg(v.me.avatar)}<b>${esc(v.me.name)}${v.is_vip ? " 👑" : ""}</b><span class="score" id="score">${v.me.total}</span>`;
    $("#meBox").dataset.sig = meSig;
    if (prevTotal != null && v.me.total !== prevTotal) { const s = $("#score"); requestAnimationFrame(() => { s.classList.add("bump"); setTimeout(() => s.classList.remove("bump"), 300); }); buzz(v.me.total > prevTotal ? 25 : [60, 30, 60]); }
  }
  const g = v.game;
  if (PAD.editing && v.phase !== "game") return fx(v);
  PAD.editing = false;
  if (JSON.stringify(v.me.avatar) !== JSON.stringify(ME.avatar)) { ME.avatar = Object.assign({}, v.me.avatar); localStorage.setItem("qtp-avatar", JSON.stringify(ME.avatar)); }
  const key = v.phase === "game" ? `g:${g.id}:${g.phase}:${g.view?.kind}:${g.view?.turn ?? g.view?.round ?? ""}:${g.view?.drawing ?? ""}` : v.phase + (v.is_vip ? ":vip" : "");
  const fresh = key !== PAD.key;
  PAD.key = key;
  const app = $("#app");
  if (fresh) { app.onclick = null; PG.cleanup && PG.cleanup(); }
  $("#emotes").hidden = !(v.phase !== "game" || g.phase === "intro" || g.view?.kind === "spectate");
  if (v.phase === "lobby") lobby(v, fresh);
  else if (v.phase === "podium") { if (fresh) podium(v); }
  else if (g.view?.kind === "intro") { if (fresh) intro(v); }
  else if (g.view?.kind === "spectate") { if (fresh) app.innerHTML = `<div class="view center"><div class="hero-av bob">${AV.svg(v.me.avatar)}</div><p class="mid">${esc(g.name)} is on!</p><p class="muted">You joined mid-game. You're in the next one. Cheer from the couch!</p></div>`; }
  else {
    const R = PG[g.id];
    if (fresh) { app.innerHTML = `<div class="view"></div>`; R.mount(v, $(".view", app)); }
    R.update(v, $(".view", app));
  }
  fx(v);
}

function fx(v) {
  const list = v.fx || [];
  if (PAD.lastFx === null) { PAD.lastFx = list.length ? list.at(-1).id : 0; return; }
  for (const f of list) {
    if (f.id <= PAD.lastFx) continue;
    PAD.lastFx = f.id;
    if (f.kind === "start") buzz([30, 50, 30, 50, 80]);
    if (f.kind === "correct" && f.pid === v.me.pid) buzz([30, 30, 90]);
    if (f.kind === "hint") buzz(15);
  }
}

function lobby(v, fresh) {
  const app = $("#app");
  if (fresh || !$("#lobbyBox")) {
    app.innerHTML = `<div class="view" id="lobbyBox"><div class="center">
      <div class="hero-av bob" id="heroAv"></div>
      <p class="big">You're in!</p><p class="muted" id="lobbyMsg"></p>
      <button class="qt-btn" id="editLook">Change my look</button></div>
      <div id="vipBox"></div></div>`;
    $("#editLook").onclick = () => editLook();
  }
  $("#heroAv").innerHTML = AV.svg(v.me.avatar);
  const n = v.players.filter(p => p.online).length;
  $("#lobbyMsg").textContent = v.is_vip ? (n === 1 ? "Playing solo? Pick a game below, or wait for friends to scan the TV." : "You're the party boss. Pick a game!")
    : `Look at the big screen. ${pname(v.vip)} picks the game.`;
  const vb = $("#vipBox");
  const sig = v.is_vip + JSON.stringify(v.catalog);
  if (vb.dataset.sig !== sig) {
    vb.dataset.sig = sig;
    vb.innerHTML = v.is_vip ? `<div class="picker"><span class="boss">👑 You're the boss</span>${v.catalog.map(c => `<button class="gbtn" style="--gc:${c.color}" data-game="${c.id}" ${c.ok ? "" : "disabled"}><span class="ic">${GICON[c.id] || "🎲"}</span><span><b>${esc(c.name)}</b><small>${c.ok ? esc(c.tagline) : `Needs ${c.min}+ players`}</small></span></button>`).join("")}</div>` : "";
    vb.onclick = e => { const b = e.target.closest("[data-game]"); if (b && !b.disabled) { buzz(20); send({ act: "start", game: b.dataset.game }); } };
  }
}

function editLook() {
  const app = $("#app");
  PAD.key = "edit"; PAD.editing = true;
  app.innerHTML = `<div class="view"><p class="mid">Your look</p><input class="qt-input" id="nm" maxlength="12" value="${esc(PAD.v.me.name)}">${builderHTML()}<button class="qt-btn primary huge" id="done">Done</button></div>`;
  ME.avatar = Object.assign({}, PAD.v.me.avatar);
  paintBuilder();
  let t = null;
  wireBuilder(() => { clearTimeout(t); t = setTimeout(() => send({ act: "profile", avatar: ME.avatar }), 150); });
  $("#done").onclick = () => {
    const name = $("#nm").value.trim();
    if (name) { ME.name = name; localStorage.setItem("qtp-name", name); }
    send({ act: "profile", avatar: ME.avatar, name: name || undefined });
    PAD.key = ""; PAD.editing = false; render(PAD.v);
  };
}

function intro(v) {
  const g = v.game;
  $("#app").innerHTML = `<div class="view center"><span class="tag hot">Next up</span><p class="big" style="color:${g.color}">${esc(g.name)}</p>
    <p class="muted">${esc(g.tagline)}</p><ol style="text-align:left;font-weight:600;line-height:1.4">${g.how.map(h => `<li>${esc(h)}</li>`).join("")}</ol>
    ${v.is_vip ? `<button class="qt-btn primary huge" id="skip">Everyone ready? Go!</button>` : `<p class="muted">Starting in a moment…</p>`}</div>`;
  const s = $("#skip");
  if (s) s.onclick = () => { buzz(20); send({ act: "next" }); };
}

function podium(v) {
  const L = v.last, me = v.me.pid;
  const place = L.order.indexOf(me) + 1, gain = L.scores[me] || 0, won = L.winners.includes(me);
  $("#app").innerHTML = `<div class="view center">
    <div class="hero-av ${won ? "bob" : ""}">${AV.svg(v.me.avatar)}</div>
    <p class="big">${place ? (won ? "You won! 🏆" : ["", "1st!", "2nd place!", "3rd place!"][place] || `#${place}`) : "Game over"}</p>
    <p class="muted">${esc(L.game.name)}: +${gain} points. Party total ${v.me.total}.</p>
    ${v.is_vip ? `<button class="qt-btn primary huge" data-game="${L.game.id}">Play again</button><button class="qt-btn huge" id="toLobby">Pick another game</button>` : `<p class="muted">${pname(v.vip)} picks what's next.</p>`}</div>`;
  if (won) { confetti(90); buzz([40, 40, 40, 40, 120]); }
  $("#app").onclick = e => {
    if (e.target.closest("[data-game]")) send({ act: "start", game: L.game.id });
    if (e.target.closest("#toLobby")) send({ act: "lobby" });
  };
}

/* timers */
function frame() {
  for (const el of $$("[data-tend]")) {
    const left = Math.max(0, +el.dataset.tend - Clock.now()), tot = +el.dataset.ttot || 1;
    el.firstElementChild.style.transform = `scaleX(${left / tot})`;
    el.classList.toggle("low", left < 5 && tot > 8);
  }
  for (const el of $$("[data-tsecs]")) el.textContent = Math.ceil(Math.max(0, +el.dataset.tsecs - Clock.now()));
  requestAnimationFrame(frame);
}
requestAnimationFrame(frame);

$("#emotes").innerHTML = ["😂", "🔥", "😱", "👏", "😈"].map(e => `<button data-e="${e}">${e}</button>`).join("");
$("#emotes").onclick = e => { const b = e.target.closest("[data-e]"); if (b) { buzz(12); send({ act: "emote", e: b.dataset.e }); } };
document.addEventListener("visibilitychange", () => { if (document.visibilityState === "visible" && ME.token && !PAD.stream) connect(); });
addEventListener("resize", () => PG.resize && PG.resize());

if (ME.token) connect(); else showJoin();
