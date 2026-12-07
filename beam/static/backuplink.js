/* Phone backup card on the Beam page. Only inside the Beam phone app (1.7.0+), which does the copying.
   Server: phonebackup.py. Restore view on the PC: /backup (QT Suite tab "Backup"). */
(function () {
  const N = window.BeamBackup;
  if (!N || !N.state) return;
  const after = document.querySelector(".card.lens-link") || document.querySelector(".card.send");
  if (!after) return;
  const CATS = [["camera", "Camera"], ["whatsapp", "WhatsApp"], ["chats", "Telegram"], ["pictures", "Pictures"],
    ["videos", "Videos"], ["documents", "Documents + downloads"], ["audio", "Music + recordings"], ["other", "Everything else"]];
  const DATA = [["contacts", "Contacts"], ["sms", "Texts"], ["calls", "Call log"], ["apps", "App list"]];
  const card = document.createElement("section");
  card.className = "card bk-link";
  card.innerHTML = `
    <div class="card-h"><h2>Phone backup</h2><span class="hint" id="bkHint">Weekly, to the PC</span></div>
    <p class="bk-text" id="bkText"></p>
    <div class="bk-bar" id="bkBar" hidden><i id="bkFill"></i></div>
    <div class="bk-warn" id="bkWarn" hidden></div>
    <div class="bk-row">
      <button class="btn primary" id="bkGo"></button>
      <button class="btn" id="bkFiles" hidden>Allow all files</button>
      <button class="btn ghost sm" id="bkMore" hidden>What to back up</button>
    </div>
    <div class="bk-opts" id="bkOpts" hidden>
      <div class="bk-lbl">Files</div><div class="bk-chips" id="bkCats"></div>
      <div class="bk-lbl">Phone data</div><div class="bk-chips" id="bkData"></div>
      <div class="bk-lbl">When</div>
      <div class="bk-chips">
        <select id="bkEvery"><option value="1">Every day</option><option value="3">Every 3 days</option><option value="7">Every week</option><option value="14">Every 2 weeks</option></select>
        <button class="bk-chip" id="bkWifi">Wi-Fi only</button><button class="bk-chip" id="bkCharge">Only while charging</button>
      </div>
      <button class="btn ghost sm" id="bkOff">Turn off</button>
    </div>`;
  after.after(card);
  const $ = id => card.querySelector("#" + id);
  let st = {};
  const size = b => { b = b || 0; const u = ["B", "KB", "MB", "GB"]; let i = 0; while (b >= 1024 && i < 3) { b /= 1024; i++; } return (i ? b.toFixed(1) : b) + " " + u[i]; };
  const ago = ms => { if (!ms) return "never"; const m = Math.round((Date.now() - ms) / 60000); return m < 1 ? "just now" : m < 60 ? m + " min ago" : m < 1440 ? Math.round(m / 60) + " h ago" : Math.round(m / 1440) + " days ago"; };

  function chips(el, list, on, key) {
    el.innerHTML = list.map(([id, label]) => `<button class="bk-chip ${on.includes(id) ? "on" : ""}" data-id="${id}">${label}</button>`).join("");
    el.onclick = e => {
      const b = e.target.closest(".bk-chip"); if (!b) return;
      b.classList.toggle("on");
      N.set(JSON.stringify({ [key]: [...el.querySelectorAll(".bk-chip.on")].map(x => x.dataset.id).join(",") }));
    };
  }

  function paint() {
    try { st = JSON.parse(N.state() || "{}"); } catch (e) { st = {}; }
    let t;
    if (!st.on) t = "Copies this phone to your PC once a week: photos, videos, WhatsApp, documents, contacts and texts. Only what's new moves after the first time, over Wi-Fi or Tailscale. Nothing is deleted anywhere.";
    else if (st.running) t = st.progress || "Backing up…";
    else t = `${(st.files || 0).toLocaleString()} files · backed up ${ago(st.lastOk)}` + (st.msg ? ` · ${st.msg}` : "");
    $("bkText").textContent = t;
    $("bkGo").textContent = !st.on ? "Start" : st.running ? "Pause" : "Back up now";
    $("bkHint").textContent = !st.on ? "Weekly, to the PC" : st.running ? size(st.sent) + " sent" : "Every " + (st.every === 7 ? "week" : st.every + " days");
    $("bkBar").hidden = !st.running;
    if (st.running) $("bkFill").style.width = (st.total ? Math.max(3, st.done / st.total * 100) : 3) + "%";
    $("bkMore").hidden = !st.on;
    $("bkFiles").hidden = !st.on || st.allFiles || !st.canAllFiles;
    const warn = [];
    if (st.on && !st.allFiles && st.canAllFiles) warn.push("Without “All files access” only photos, videos and audio are copied. Allow it for documents, downloads and WhatsApp.");
    if (st.on && !st.media) warn.push("Beam can't see your photos yet.");
    const d = st.data || [];
    if (st.on && ((d.includes("contacts") && !st.contactsPerm) || (d.includes("sms") && !st.smsPerm) || (d.includes("calls") && !st.callsPerm)))
      warn.push("Some phone data needs your OK. Tap here to allow it.");
    if (st.on && st.wifi && !st.unmetered && !st.running) warn.push("On mobile data: weekly backups wait for Wi-Fi. Back up now still works.");
    $("bkWarn").hidden = !warn.length;
    $("bkWarn").textContent = warn.join(" ");
    if (!$("bkOpts").hidden) return;
    chips($("bkCats"), CATS, st.cats || [], "cats");
    chips($("bkData"), DATA, st.data || [], "data");
    $("bkEvery").value = String(st.every || 7);
    $("bkWifi").classList.toggle("on", !!st.wifi);
    $("bkCharge").classList.toggle("on", !!st.charging);
  }
  $("bkGo").onclick = () => { if (!st.on) N.turnOn(); else if (st.running) N.pause(); else N.backupNow(); setTimeout(paint, 500); };
  $("bkFiles").onclick = () => N.openAllFiles();
  $("bkWarn").onclick = () => N.askPermissions();
  $("bkMore").onclick = () => { paint(); $("bkOpts").hidden = !$("bkOpts").hidden; };
  $("bkEvery").onchange = e => N.set(JSON.stringify({ every: +e.target.value }));
  $("bkWifi").onclick = e => { e.target.classList.toggle("on"); N.set(JSON.stringify({ wifi: e.target.classList.contains("on") })); };
  $("bkCharge").onclick = e => { e.target.classList.toggle("on"); N.set(JSON.stringify({ charging: e.target.classList.contains("on") })); };
  $("bkOff").onclick = () => { N.turnOff(); $("bkOpts").hidden = true; paint(); };

  // the PC asked for a backup or queued files to come back: do it now while Beam is open
  let lastAsk = 0;
  async function check() {
    if (!st.on || st.running) return;
    try {
      const r = await fetch("/api/backup/hello", { credentials: "same-origin" });
      if (!r.ok) return;
      const h = await r.json();
      if (Date.now() - lastAsk < 60000) return;
      if (h.requested) { lastAsk = Date.now(); N.backupNow(); }
      else if (h.restore) { lastAsk = Date.now(); N.restoreNow(); }
    } catch (e) { }
  }
  paint();
  setTimeout(check, 1500);
  setInterval(() => { paint(); if (!st.running) check(); }, 3000);
  addEventListener("focus", paint);
})();
