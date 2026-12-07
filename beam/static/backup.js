/* Backup: browse the phone backup on the PC and send files back to the phone. Server: phonebackup.py. */
(function () {
  const $ = id => document.getElementById(id);
  const api = (p, body) => fetch("/api/backup/" + p, body === undefined ? { credentials: "same-origin" } : {
    method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body)
  }).then(r => r.json());
  const COLORS = { camera: "#ffd84d", whatsapp: "#5dff9c", chats: "#4dc3ff", pictures: "#ff9de2", videos: "#ff5fa2",
    documents: "#e8d9b5", audio: "#b28bff", other: "#7d766e" };
  const IMG = /\.(jpe?g|png|webp|gif|bmp|heic|heif)$/i, VID = /\.(mp4|mkv|webm|mov|3gp|m4v)$/i, AUD = /\.(mp3|m4a|aac|ogg|opus|wav|flac|amr)$/i;
  let S = {}, dir = "", cat = "", gone = false, view = localStorage.getItem("bk-view") || "grid", sel = new Set(), rows = [], lastClick = -1;

  const size = b => { b = b || 0; const u = ["B", "KB", "MB", "GB", "TB"]; let i = 0; while (b >= 1024 && i < 4) { b /= 1024; i++; } return (i ? b.toFixed(b < 10 ? 1 : 0) : b) + " " + u[i]; };
  const num = n => (n || 0).toLocaleString();
  const date = ms => ms ? new Date(ms).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" }) : "";
  const ago = s => { if (!s) return "never"; const m = (Date.now() / 1000 - s) / 60; return m < 1 ? "just now" : m < 60 ? Math.round(m) + " min ago" : m < 1440 ? Math.round(m / 60) + " h ago" : Math.round(m / 1440) + " days ago"; };
  const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
  function toast(t) { const el = $("toast"); el.textContent = t; el.hidden = false; clearTimeout(toast.t); toast.t = setTimeout(() => el.hidden = true, 3200); }

  // ---------------------------------------------------------------- status
  async function status() {
    try { S = await api("status"); } catch (e) { $("pillText").textContent = "Beam isn't answering"; $("pill").className = "pill bad"; return; }
    const pill = $("pill"), live = S.live;
    if (live) { pill.className = "pill run"; $("pillText").textContent = "Backing up now"; }
    else if (!S.last_ok) { pill.className = "pill warn"; $("pillText").textContent = "No backup yet: turn it on in the Beam phone app"; }
    else {
      const late = S.next_due && Date.now() / 1000 > S.next_due + 86400;
      pill.className = "pill " + (late ? "warn" : "ok");
      $("pillText").textContent = (S.device || "Phone") + " · backed up " + ago(S.last_ok);
    }
    $("live").hidden = !live;
    if (live) {
      const pc = live.total ? Math.min(100, live.done / live.total * 100) : 4;
      $("liveBar").style.width = pc.toFixed(1) + "%";
      $("liveTitle").textContent = live.quiet > 120 ? "Waiting for the phone…" : "Backing up " + (S.device || "the phone");
      $("liveNums").textContent = `${num(live.done)} / ${num(live.total)} checked · ${num(live.new + live.changed)} saved · ${size(live.bytes)}`;
      $("liveNow").textContent = live.now || "";
    }
    $("sFiles").textContent = num(S.files);
    $("sSize").textContent = size(S.bytes);
    $("sGone").textContent = num(S.gone);
    if (S.next_due) {
      const d = Math.round((S.next_due - Date.now() / 1000) / 86400);
      $("sNext").textContent = d > 1 ? "in " + d + " days" : d >= 0 ? (d ? "tomorrow" : "today") : "due now";
      $("sNextLbl").textContent = `next backup (every ${S.every} day${S.every > 1 ? "s" : ""})`;
    }
    $("nowBtn").disabled = !!live;
    $("nowBtn").textContent = live ? "Backing up…" : S.requested ? "Asked the phone" : "Back up now";
    const rb = $("restoreBar");
    rb.hidden = !S.restore;
    if (S.restore) $("restoreText").textContent = `${num(S.restore)} file${S.restore > 1 ? "s" : ""} waiting to go back to the phone. They go next time Beam checks in (open Beam on the phone to send them right away).`;
    drawMix();
  }

  function drawMix() {
    const cats = S.by_cat || [], tot = cats.reduce((a, c) => a + (c.bytes || 0), 0) || 1;
    $("mixBar").innerHTML = cats.map(c => `<i title="${esc(S.labels?.[c.cat] || c.cat)} · ${size(c.bytes)}" style="flex-grow:${(c.bytes || 0) / tot};background:${COLORS[c.cat] || "#888"}"></i>`).join("");
    $("cats").innerHTML = `<button class="chip ${cat ? "" : "on"}" data-c="">Everything <small>${num(S.files)}</small></button>` +
      cats.map(c => `<button class="chip ${cat === c.cat ? "on" : ""}" data-c="${c.cat}"><span class="dot" style="background:${COLORS[c.cat]}"></span>${esc(S.labels?.[c.cat] || c.cat)} <small>${num(c.n)} · ${size(c.bytes)}</small></button>`).join("");
  }
  $("cats").onclick = e => { const b = e.target.closest(".chip"); if (!b) return; cat = b.dataset.c; dir = ""; drawMix(); load(); };

  // ------------------------------------------------------------------ files
  async function load() {
    const q = $("q").value.trim();
    let r;
    if (q || (gone && !dir)) r = await api(`search?q=${encodeURIComponent(q)}&cat=${cat}&gone=${gone ? 1 : 0}`);
    else r = await api(`ls?dir=${encodeURIComponent(dir)}&cat=${cat}&gone=${gone ? 1 : 0}&sort=${$("sort").value}`);
    rows = [...(r.dirs || []).map(d => ({ dir: true, ...d, p: (dir ? dir + "/" : "") + d.name })), ...(r.files || [])];
    sel.clear(); lastClick = -1;
    crumbs(q);
    draw();
  }
  function crumbs(q) {
    const parts = dir ? dir.split("/") : [];
    $("crumbs").innerHTML = q ? `<button data-d="">Phone</button><span>›</span><button>Search “${esc(q)}”</button>` :
      `<button data-d="">Phone</button>` + parts.map((p, i) => `<span>›</span><button data-d="${esc(parts.slice(0, i + 1).join("/"))}">${esc(p)}</button>`).join("");
  }
  $("crumbs").onclick = e => { const b = e.target.closest("button[data-d]"); if (!b) return; $("q").value = ""; dir = b.dataset.d; load(); };

  function draw() {
    const g = $("grid");
    g.className = "grid" + (view === "list" ? " list" : "");
    $("viewBtn").textContent = view === "list" ? "Grid" : "List";
    $("empty").hidden = rows.length > 0;
    if (!rows.length) $("empty").innerHTML = S.files ? "<b>Nothing here</b>Try another folder or search." :
      "<b>No backup yet</b>In the Beam app on your phone, open the Phone backup card and tap Start. The first one copies everything; after that only what's new.";
    g.innerHTML = rows.slice(0, 1500).map((r, i) => {
      const c = COLORS[r.dir ? catOf(r.p + "/") : r.cat] || "var(--qt-accent)";
      const th = r.dir ? `<span class="fold" style="--c:${c}"></span>`
        : (IMG.test(r.name) || VID.test(r.name)) ? `<img loading="lazy" alt="" src="/api/backup/thumb?p=${encodeURIComponent(r.p)}" onerror="this.replaceWith(Object.assign(document.createElement('span'),{className:'ext',textContent:'${ext(r.name)}'}))">`
        : `<span class="ext" style="--c:${c}">${ext(r.name)}</span>`;
      return `<div class="tile${sel.has(r.p) ? " sel" : ""}" data-i="${i}" style="animation-delay:${Math.min(i, 40) * 12}ms">
        <div class="th">${th}</div>${r.gone ? '<span class="badge">deleted on phone</span>' : ""}${!r.dir && VID.test(r.name) ? '<span class="vid"></span>' : '<span class="tick"></span>'}
        <div class="nm" title="${esc(r.p)}">${esc(r.name)}</div>
        <div class="sub">${r.dir ? num(r.n) + " files · " + size(r.bytes) : size(r.size)}</div><div class="sub d">${date(r.m)}</div></div>`;
    }).join("");
    selbar();
  }
  const ext = n => (n.includes(".") ? n.split(".").pop() : "file").slice(0, 5).replace(/[^a-z0-9]/gi, "");
  function catOf(p) {
    if (p.startsWith("DCIM/")) return "camera";
    if (p.startsWith("Android/media/com.whatsapp")) return "whatsapp";
    if (p.startsWith("Android/media/org.telegram")) return "chats";
    if (p.startsWith("Pictures/")) return "pictures";
    if (p.startsWith("Movies/")) return "videos";
    if (p.startsWith("Documents/") || p.startsWith("Download/")) return "documents";
    return /^(Music|Recordings|Podcasts|Audiobooks|Ringtones|Notifications|Alarms|Call)\//.test(p) ? "audio" : "other";
  }

  $("grid").onclick = e => {
    const t = e.target.closest(".tile"); if (!t) return;
    const i = +t.dataset.i, r = rows[i];
    if (e.target.closest(".tick") || e.ctrlKey || e.metaKey || e.shiftKey) {
      if (e.shiftKey && lastClick >= 0) { const [a, b] = [Math.min(lastClick, i), Math.max(lastClick, i)]; for (let k = a; k <= b; k++) sel.add(rows[k].p + (rows[k].dir ? "/" : "")); }
      else { const k = r.p + (r.dir ? "/" : ""); sel.has(k) ? sel.delete(k) : sel.add(k); }
      lastClick = i;
      document.querySelectorAll(".tile").forEach(el => el.classList.toggle("sel", sel.has(rows[+el.dataset.i].p + (rows[+el.dataset.i].dir ? "/" : ""))));
      return selbar();
    }
    if (r.dir) { dir = r.p; $("q").value = ""; return load(); }
    open(r);
  };
  function selbar() {
    $("selbar").hidden = !sel.size;
    const dirs = [...sel].filter(p => p.endsWith("/")).length;
    $("selText").textContent = `${sel.size - dirs ? sel.size - dirs + " file" + (sel.size - dirs > 1 ? "s" : "") : ""}${dirs && sel.size - dirs ? " + " : ""}${dirs ? dirs + " folder" + (dirs > 1 ? "s" : "") : ""}`;
    $("revealBtn").hidden = sel.size !== 1;
  }
  async function sendBack(paths) {
    const r = await api("restore", { paths });
    toast(r.added ? `${num(r.added)} going back to the phone` : "Already on its way");
    sel.clear(); draw(); status();
  }
  $("sendBack").onclick = () => sendBack([...sel]);
  $("revealBtn").onclick = () => api("reveal", { p: [...sel][0].replace(/\/$/, "") });
  $("selClear").onclick = () => { sel.clear(); draw(); };
  $("restoreCancel").onclick = async () => { await api("cancel-restore", {}); toast("Restore cancelled"); status(); };

  // ----------------------------------------------------------------- viewer
  let cur = null;
  function open(r) {
    cur = r;
    const u = "/api/backup/file?p=" + encodeURIComponent(r.p);
    $("vName").textContent = r.name;
    $("vMeta").textContent = `${size(r.size)} · ${date(r.m)} · ${r.p}${r.gone ? " · deleted on the phone" : ""}${r.v ? ` · ${r.v} older version${r.v > 1 ? "s" : ""} in Versions` : ""}`;
    const b = $("vBody");
    b.innerHTML = IMG.test(r.name) && !/heic|heif/i.test(r.name) ? `<img src="${u}">` : VID.test(r.name) ? `<video src="${u}" controls autoplay></video>`
      : AUD.test(r.name) ? `<audio src="${u}" controls autoplay></audio>` : /\.pdf$/i.test(r.name) ? `<iframe src="${u}"></iframe>`
      : /\.(txt|json|csv|log|md|vcf|xml)$/i.test(r.name) && r.size < 2e6 ? "<pre>Loading…</pre>"
      : `<div class="empty"><b>${esc(ext(r.name).toUpperCase())}</b>No preview for this kind of file. Save a copy or send it back to the phone.</div>`;
    if (b.querySelector("pre")) fetch(u).then(x => x.text()).then(t => b.querySelector("pre").textContent = t);
    $("viewer").hidden = false;
  }
  function closeV() { $("viewer").hidden = true; $("vBody").innerHTML = ""; }
  $("vClose").onclick = closeV;
  $("vBack").onclick = () => { sendBack([cur.p]); closeV(); };
  $("vDl").onclick = () => { location.href = "/api/backup/file?dl=1&p=" + encodeURIComponent(cur.p); };

  // ------------------------------------------------------------------- data
  let days = [];
  async function loadData() {
    const d = await api("data");
    days = d.days || [];
    $("day").innerHTML = days.map(x => `<option>${x.day}</option>`).join("") || "<option>none yet</option>";
    drawData();
  }
  async function drawData() {
    const day = $("day").value, d = days.find(x => x.day === day) || { files: {} }, f = d.files;
    const card = (id, title, have, text, btns) => $(id).innerHTML = `<h3>${title}</h3><p>${have ? text : "Not in this backup. Switch it on in the Beam app's Phone backup card."}</p>${have ? btns : ""}`;
    const dl = n => `<a class="btn sm" href="/api/backup/data/${day}/${n}">Save a copy</a>`;
    card("dContacts", `${num(f["contacts.vcf"]?.n)} contacts`, f["contacts.vcf"], "Every contact as one vCard file. Send it to the phone and tap the notification to import.",
      `<div class="row"><button class="btn sm primary" id="vcfBack">Send to phone</button>${dl("contacts.vcf")}</div>`);
    card("dApps", `${num(f["apps.json"]?.n)} apps`, f["apps.json"], "The apps you installed, so a new phone can be set up the same.", `<ul id="appList"></ul>${f["apps.json"] ? dl("apps.json") : ""}`);
    card("dCalls", `${num(f["calls.json"]?.n)} calls`, f["calls.json"], "Your call history.", `<ul id="callList"></ul>${f["calls.json"] ? dl("calls.json") : ""}`);
    if ($("vcfBack")) $("vcfBack").onclick = async () => { const r = await api("restore-data", { day, name: "contacts.vcf" }); toast(r.error || "Contacts going to the phone"); status(); };
    const get = n => fetch(`/api/backup/data/${day}/${n}`).then(r => r.json()).catch(() => []);
    if (f["apps.json"]) get("apps.json").then(a => $("appList").innerHTML = a.sort((x, y) => (x.name || "").localeCompare(y.name || "")).map(x => `<li><span>${esc(x.name)}</span><span>${esc(x.v || "")}</span></li>`).join(""));
    if (f["calls.json"]) get("calls.json").then(a => $("callList").innerHTML = a.slice(-120).reverse().map(x => `<li><span>${["", "↙", "↗", "✕"][x.k] || ""} ${esc(x.who || x.n)}</span><span>${new Date(x.t).toLocaleString()}</span></li>`).join(""));
    const t = await api("sms?day=" + day);
    $("smsList").innerHTML = (t.threads || []).map(x => `<button data-a="${esc(x.a)}"><b>${esc(x.a)} <small style="display:inline">· ${x.n}</small></b><small>${esc(x.last)}</small></button>`).join("") || '<p class="muted" style="padding:14px">No messages in this backup.</p>';
  }
  $("day").onchange = drawData;
  $("smsList").onclick = async e => {
    const b = e.target.closest("button"); if (!b) return;
    document.querySelectorAll(".sms-list button").forEach(x => x.classList.toggle("on", x === b));
    const t = await api(`sms?day=${$("day").value}&who=${encodeURIComponent(b.dataset.a)}`);
    const c = $("smsChat");
    c.innerHTML = (t.msgs || []).map(m => `<div class="msg ${m.k === 2 ? "me" : ""}">${esc(m.b)}<time>${new Date(m.t).toLocaleString()}</time></div>`).join("");
    c.scrollTop = c.scrollHeight;
  };

  // ------------------------------------------------------------------- runs
  async function loadRuns() {
    const r = await api("runs");
    $("runList").innerHTML = (r.runs || []).map(x => `<li class="card ${x.complete ? "" : "part"}">
      <div class="when">${new Date(x.started * 1000).toLocaleString(undefined, { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}
        <span class="tag">${esc({ weekly: "weekly", now: "from phone", pc: "from PC", test: "test" }[x.trigger] || x.trigger || "run")}</span>${x.ended ? (x.complete ? "" : '<span class="tag">paused</span>') : '<span class="tag">running</span>'}</div>
      <div class="nums"><span><b>${num(x.scanned)}</b> checked</span><span><b>${num(x.new)}</b> new</span><span><b>${num(x.changed)}</b> changed</span>
        <span><b>${num(x.gone)}</b> deleted on phone</span><span><b>${size(x.bytes)}</b> sent</span>${x.ended ? `<span>${Math.max(1, Math.round((x.ended - x.started) / 60))} min</span>` : ""}
        ${x.errors ? `<span><b>${x.errors}</b> unreadable</span>` : ""}</div></li>`).join("") || '<div class="empty"><b>No runs yet</b></div>';
  }

  // ------------------------------------------------------------------- tabs
  function tab(name) {
    document.querySelectorAll(".tabs button").forEach(b => b.classList.toggle("on", b.dataset.tab === name));
    document.querySelectorAll(".pane").forEach(p => p.hidden = p.id !== name);
    const on = document.querySelector(".tabs button.on");
    $("tabPill").style.left = on.offsetLeft + "px"; $("tabPill").style.width = on.offsetWidth + "px";
    if (name === "data") loadData();
    if (name === "runs") loadRuns();
    $("selbar").hidden = name !== "files" || !sel.size;
  }
  $("tabs").onclick = e => { const b = e.target.closest("button"); if (b) tab(b.dataset.tab); };

  // ----------------------------------------------------------------- wiring
  let qt;
  $("q").oninput = () => { clearTimeout(qt); qt = setTimeout(load, 220); };
  $("sort").onchange = load;
  $("goneBtn").onclick = () => { gone = !gone; $("goneBtn").classList.toggle("on", gone); load(); };
  $("viewBtn").onclick = () => { view = view === "list" ? "grid" : "list"; localStorage.setItem("bk-view", view); draw(); };
  $("folderBtn").onclick = () => api("reveal", { p: "" });
  $("nowBtn").onclick = async () => { await api("request", {}); toast("Asked the phone. It starts within the hour on Wi-Fi, or right away when you open Beam."); status(); };
  addEventListener("keydown", e => {
    if (e.key === "Escape") { if (!$("viewer").hidden) closeV(); else { sel.clear(); draw(); } }
    if (e.target.tagName === "INPUT") return;
    if (e.key === "/") { e.preventDefault(); $("q").focus(); }
    if (e.key === "g") $("viewBtn").click();
    if (e.key === "Backspace" && dir) { dir = dir.split("/").slice(0, -1).join("/"); load(); }
  });
  // the backup is private to the PC: on the phone (or laptop) say so instead of a misleading "No backup yet"
  fetch("/api/backup/status", { credentials: "same-origin" }).then(r => {
    if (r.status !== 403) return status().then(load);
    document.body.classList.add("bk-pconly");
    const m = document.createElement("div"); m.className = "bk-lock";
    m.innerHTML = '<svg viewBox="0 0 24 24" width="54" height="54" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="10" width="16" height="11" rx="2.5"/><path class="bk-shackle" d="M8 10V7a4 4 0 0 1 8 0v3"/><circle cx="12" cy="15.5" r="1.4"/></svg>' +
      "<b>Open this on your PC</b><span>Your phone backup stays private to the PC. Browse and restore it there, in Beam or QT Suite.</span>" +
      '<a class="btn" href="/">Back to Beam</a>';
    document.body.appendChild(m);
  }).catch(() => status().then(load));
  tab("files");
  setInterval(() => { if (!document.hidden && !document.body.classList.contains("bk-pconly")) status(); }, 4000);
})();
