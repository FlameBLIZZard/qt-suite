/* QT Party: each mini-game's phone controls. mount() once per phase, update() for live bits. */
"use strict";
const PG = {
  cleanup: null,

  /* ======================================================== Scrawl Brawl === */
  scrawl: {
    canvas: null, log: [], turn: null,
    mount(v, root) {
      const g = v.game, w = g.view, ph = g.phase;
      PG.cleanup = () => { this.stop && this.stop(); this.stop = null; this.canvas = null; };
      if (ph === "pick") {
        root.innerHTML = w.drawing
          ? `${ptbar(w.timer)}<div class="center"><span class="tag hot">You draw! Turn ${w.turn}/${w.turns}</span><p class="big">Pick a word</p><p class="muted">Keep it secret. Harder words aren't worth more, but they're funnier.</p>
             <div class="word-pick">${w.choices.map((c, i) => `<button class="qt-btn huge" data-w="${esc(c)}">${esc(c)} <span class="tag">${["easy", "medium", "tricky"][i]}</span></button>`).join("")}</div></div>`
          : `${ptbar(w.timer)}<div class="center"><p class="big">${pname(w.drawer)} is picking a word…</p><p class="muted">Get your guessing thumbs ready.</p></div>`;
        root.onclick = e => { const b = e.target.closest("[data-w]"); if (b) { buzz(20); send({ act: "pick", word: b.dataset.w }); } };
        return;
      }
      if (ph === "reveal") {
        root.innerHTML = `<div class="center"><p class="muted">The word was</p><p class="big" style="text-transform:capitalize">${esc(w.word)}</p><p class="mid" style="color:var(--qt-ok)">${w.gain ? "+" + w.gain + " points" : ""}</p></div>`;
        return;
      }
      if (w.drawing) this.mountDraw(w, root);
      else this.mountGuess(w, root);
    },

    mountDraw(w, root) {
      root.innerHTML = `${ptbar(w.timer)}<div class="secret"><small>Draw this</small>${esc(w.word)}</div>
        <div class="paper" id="paper"><canvas></canvas></div>
        <div class="tools"><div class="swatches">${w.colors.map((c, i) => `<button data-c="${c}" class="${i === 0 ? "on" : ""} ${c === "#fff8ec" ? "eraser" : ""}" style="background:${c}" aria-label="${c === "#fff8ec" ? "eraser" : "colour"}"></button>`).join("")}</div></div>
        <div class="tools"><div class="sizes">${[6, 14, 32].map((s, i) => `<button class="qt-btn ${i === 1 ? "on" : ""}" data-s="${s}" aria-label="brush size"><i style="width:${4 + i * 6}px;height:${4 + i * 6}px"></i></button>`).join("")}</div>
          <span style="flex:1"></span><button class="qt-btn" data-t="u" aria-label="Undo">↶</button><button class="qt-btn danger" data-t="c" aria-label="Clear">🗑</button></div>
        <p class="note" id="gotN"></p>`;
      const cv = $("canvas", root), ink = new InkCanvas(cv);
      this.canvas = ink;
      let color = w.colors[0], size = 14, out = [], drawing = false, cur = null;
      const flush = () => {
        if (cur && cur.length > 1) { out.push(cur); }
        cur = drawing ? ["m"] : null;
        if (out.length) { const ops = out; out = []; send({ act: "ink", ops }); }
      };
      const iv = setInterval(flush, 60);
      this.stop = () => clearInterval(iv);
      const pt = e => { const r = cv.getBoundingClientRect(); return [Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)), Math.max(0, Math.min(1, (e.clientY - r.top) / r.height))].map(n => Math.round(n * 1e4) / 1e4); };
      cv.addEventListener("pointerdown", e => {
        cv.setPointerCapture(e.pointerId);
        drawing = true;
        const [x, y] = pt(e), op = ["b", color, size, x, y];
        ink.op(op, true); out.push(op); cur = ["m"];
      });
      cv.addEventListener("pointermove", e => {
        if (!drawing) return;
        let evs = e.getCoalescedEvents ? e.getCoalescedEvents() : [];
        if (!evs.length) evs = [e];
        for (const ev of evs) {
          const [x, y] = pt(ev);
          ink.op(["m", x, y], true);
          cur.push(x, y);
        }
      });
      const up = () => { if (drawing) { drawing = false; flush(); } };
      cv.addEventListener("pointerup", up); cv.addEventListener("pointercancel", up);
      root.onclick = e => {
        const c = e.target.closest("[data-c]"), s = e.target.closest("[data-s]"), t = e.target.closest("[data-t]");
        if (c) { color = c.dataset.c; $$("[data-c]", root).forEach(b => b.classList.toggle("on", b === c)); if (color === "#fff8ec" && size < 14) size = 32; buzz(8); }
        if (s) { size = +s.dataset.s; $$("[data-s]", root).forEach(b => b.classList.toggle("on", b === s)); buzz(8); }
        if (t) { flush(); ink.op([t.dataset.t], true); send({ act: "ink", ops: [[t.dataset.t]] }); buzz(15); }
      };
    },

    mountGuess(w, root) {
      root.innerHTML = `${ptbar(w.timer)}<p class="muted" style="text-align:center">${pname(w.drawer)} is drawing. Look at the TV!</p>
        <div class="paper mini"><canvas></canvas></div>
        <div class="mask" id="mask"></div>
        <div id="gbox"><div class="guessrow"><input class="qt-input" id="guess" maxlength="40" autocomplete="off" autocapitalize="off" placeholder="Type a guess"><button class="qt-btn primary" id="gsend">Go</button></div></div>
        <p class="note" id="note"></p>`;
      this.canvas = new InkCanvas($("canvas", root));
      for (const op of this.log) this.canvas.op(op, false);
      this.canvas.redraw();
      const go = () => { const i = $("#guess"); const t = i.value.trim(); if (!t) return; send({ act: "guess", text: t }); i.value = ""; i.focus(); buzz(10); };
      $("#gsend").onclick = go;
      $("#guess").onkeydown = e => { if (e.key === "Enter") go(); };
    },

    update(v, root) {
      const w = v.game.view;
      if (w.ink_turn !== undefined && w.ink_turn !== this.turn) { this.turn = w.ink_turn; }
      if (v.game.phase !== "draw") return;
      if (w.drawing) { const n = $("#gotN", root); if (n) n.textContent = w.of ? `${w.got} of ${w.of} guessed it` : ""; return; }
      const m = $("#mask", root); if (m) m.textContent = w.mask;
      const note = $("#note", root);
      if (w.got_it && $("#gbox", root) && !$("#gbox", root).dataset.done) {
        $("#gbox", root).dataset.done = 1;
        $("#gbox", root).innerHTML = `<p class="big" style="text-align:center;color:var(--qt-ok)">Got it! 🎉</p>`;
        buzz([30, 30, 90]);
      }
      if (note && note.textContent !== w.note) {
        note.textContent = w.note || "";
        note.className = "note " + (w.got_it ? "ok" : /close/i.test(w.note || "") ? "warn" : "");
        if (w.note && !w.got_it) buzz(/close/i.test(w.note) ? [20, 20, 20] : 30);
      }
    },
    ink(m) {
      if (m.turn !== this.turn || m.from === 0) { this.log = []; if (this.canvas && m.turn !== this.turn) this.canvas.reset(); this.turn = m.turn; }
      this.log.push(...m.ops);
      if (this.canvas && this.canvas.c.isConnected && !(PAD.v?.game?.view?.drawing)) for (const op of m.ops) this.canvas.op(op, true);
    },
  },

  /* ======================================================== Fib Factory ==== */
  fib: {
    fact: w => { const p = esc(w.q).split("____"); return `<div class="fact">${p[0]}<span class="blank">&nbsp;</span>${p[1] || ""}</div>`; },
    mount(v, root) {
      const g = v.game, w = g.view, ph = g.phase;
      const tag = `<span class="tag hot" style="align-self:center">Round ${w.round}/${w.rounds}${w.mult > 1 ? " · double points!" : ""}</span>`;
      if (ph === "write") {
        root.innerHTML = `${ptbar(w.timer)}${tag}${this.fact(w)}<label class="lbl" for="fibIn">Your fib</label>
          <input class="qt-input" id="fibIn" maxlength="40" autocomplete="off" placeholder="Something believable…"><button class="qt-btn primary huge" id="fibGo">Lock it in</button><p class="note" id="note"></p>`;
        const go = () => { const t = $("#fibIn").value.trim(); if (t) { send({ act: "fib", text: t }); buzz(20); } };
        $("#fibGo").onclick = go;
        $("#fibIn").onkeydown = e => { if (e.key === "Enter") go(); };
      } else if (ph === "vote") {
        root.innerHTML = `${ptbar(w.timer)}${tag}${this.fact(w)}<p class="mid" style="text-align:center">Which one is TRUE?</p><div class="optlist" id="opts"></div>`;
        root.onclick = e => { const b = e.target.closest("[data-o]"); if (b && !b.disabled) { buzz(25); send({ act: "vote", opt: +b.dataset.o }); } };
      } else {
        root.innerHTML = `<div class="center" id="res"></div>`;
      }
    },
    update(v, root) {
      const w = v.game.view, ph = v.game.phase;
      if (ph === "write") {
        const n = $("#note", root);
        const txt = w.note || (w.mine ? `Locked in: "${w.mine}". Type again to change it.` : "");
        if (n.textContent !== txt) { n.textContent = txt; n.className = "note " + (w.note ? "warn" : "ok"); if (w.note) buzz([40, 30, 40]); }
      } else if (ph === "vote") {
        const o = $("#opts", root), sig = JSON.stringify([w.options, w.voted]);
        if (o.dataset.sig === sig) return;
        o.dataset.sig = sig;
        o.innerHTML = w.options.map((x, i) => `<button class="qt-btn ${x.own ? "mine" : ""} ${w.voted === i ? "picked" : ""}" data-o="${i}" ${x.own || w.voted != null ? "disabled" : ""}>${esc(x.text)}${x.own ? " (yours)" : ""}</button>`).join("") +
          (w.voted != null ? `<p class="note ok">Locked in. Eyes on the TV!</p>` : "");
      } else {
        const r = $("#res", root);
        const html = `<p class="big">${w.right ? "You found the truth!" : "Fooled!"}</p>
          ${w.fooled ? `<p class="mid">Your fib fooled ${w.fooled} ${w.fooled > 1 ? "people" : "person"} 😈</p>` : ""}
          <p class="mid" style="color:var(--qt-ok)">${w.gain ? "+" + w.gain : "+0"}</p>${w.answer ? `<p class="muted">The answer: <b style="text-transform:capitalize">${esc(w.answer)}</b></p>` : `<p class="muted">Watch the TV for the reveal…</p>`}`;
        if (r.innerHTML !== html) r.innerHTML = html;
      }
    },
  },

  /* ======================================================== Quick Zap ====== */
  zap: {
    mount(v, root) {
      const g = v.game, w = g.view, ph = g.phase;
      PG.cleanup = () => { this.stop && this.stop(); this.stop = null; };
      const eb = `<span class="tag hot" style="align-self:center">${w.round > w.rounds - 1 ? "Final round" : `Round ${w.round} of ${w.rounds}`}</span>`;
      if (ph === "ready") {
        root.innerHTML = `${eb}<div class="center"><p class="muted">The rule</p><p class="big">${esc(w.rule)}</p><p class="mid">Watch THIS screen 👀</p>${ptbar(w.timer)}${w.best ? `<p class="muted">Your best: ${w.best} ms</p>` : ""}</div>`;
      } else if (ph === "go") {
        this.arena(w, root);
      } else if (ph === "result") {
        const r = w.mine || { hit: "miss" };
        root.innerHTML = `${eb}<div class="center">${r.hit === "target" ? `<p class="bigms">${r.ms} ms</p><p class="mid">${w.place === 1 && v.players.length > 1 ? "Fastest! ⚡" : w.place ? "#" + w.place : ""}</p>` : `<p class="big">${{ decoy: "Fell for a fake!", early: "Too early!", miss: "Too slow!" }[r.hit] || ""}</p>`}
          <p class="mid" style="color:${(r.pts || 0) < 0 ? "var(--qt-bad)" : "var(--qt-ok)"}">${r.pts > 0 ? "+" : ""}${r.pts || 0}</p>${w.best ? `<p class="muted">Best this game: ${w.best} ms</p>` : ""}</div>`;
      } else if (ph === "mash_ready") {
        root.innerHTML = `${eb}<div class="center"><p class="big">Get ready to MASH!</p><p class="muted">Tap the big button as fast as you can for 6 seconds.</p>${ptbar(w.timer)}</div>`;
      } else if (ph === "mash") {
        this.masher(w, root);
      } else if (ph === "mash_result") {
        const r = w.mine || {};
        root.innerHTML = `${eb}<div class="center"><p class="bigms">${r.n || 0} taps</p><p class="mid" style="color:var(--qt-ok)">+${r.pts || 0}</p><p class="muted">${((r.n || 0) / 6).toFixed(1)} taps a second</p></div>`;
      }
    },

    arena(w, root) {
      // the arena covers the whole phone, so it lives on <body> (a moving parent would trap position:fixed)
      root.innerHTML = `<div class="center"><p class="mid">Eyes on your screen!</p></div>`;
      document.body.insertAdjacentHTML("beforeend", `<div class="arena" id="arena"><div class="rule-mini">${esc(w.rule)}</div><div class="wait-dot">wait for it…</div><div id="stim"></div></div>`);
      const A = $("#arena"), S = $("#stim", A);
      const base = performance.now() + (w.t0 - Clock.now()) * 1000;
      let idx = -1, shownAt = 0, done = !!w.mine;
      const timers = [];
      const show = i => {
        idx = i;
        $(".wait-dot", A) && $(".wait-dot", A).remove();
        S.innerHTML = zapStim(w.seq[i]);
        requestAnimationFrame(() => { shownAt = performance.now(); });
        if (w.seq[i].target) timers.push(setTimeout(() => { if (!done) verdict("miss"); }, w.after * 1000 + 200));
      };
      w.seq.forEach((s, i) => timers.push(setTimeout(() => !done && show(i), Math.max(0, base + s.at * 1000 - performance.now()))));
      const verdict = (hit, ms) => {
        done = true;
        timers.forEach(clearTimeout);
        const good = hit === "target";
        A.insertAdjacentHTML("beforeend", `<div class="verdict ${good ? "good" : "bad"}"><div><b>${good ? ms + " ms" : { decoy: "ZAPPED!", early: "TOO EARLY!", miss: "TOO SLOW" }[hit]}</b><p class="muted">${good ? "Nice reflexes!" : hit === "miss" ? "" : "That wasn't it…"}</p></div></div>`);
        buzz(good ? 30 : [80, 40, 80]);
        if (hit !== "miss") send({ act: "zap", r: w.r, hit, ms: good ? ms : 0 });
      };
      A.addEventListener("pointerdown", e => {
        e.preventDefault();
        if (done) return;
        const now = performance.now();
        if (idx < 0) return verdict("early");
        const s = w.seq[idx];
        if (!s.target) return verdict("decoy");
        verdict("target", Math.round(now - (shownAt || now)));
      });
      if (done) verdict(w.mine.hit === "target" ? "target" : w.mine.hit, w.mine.ms);
      this.stop = () => { timers.forEach(clearTimeout); A.remove(); };
    },

    masher(w, root) {
      let n = w.n || 0, sent = n;
      root.innerHTML = `${ptbar(w.timer)}<button class="mashbtn" id="mash">MASH!<small id="mn">${n}</small></button>`;
      const b = $("#mash", root);
      b.addEventListener("pointerdown", e => {
        e.preventDefault(); n++; $("#mn").textContent = n;
        b.classList.add("hit"); setTimeout(() => b.classList.remove("hit"), 50);
        if (n % 5 === 0) buzz(6);
      });
      const iv = setInterval(() => { if (n !== sent) { sent = n; send({ act: "mash", n }); } }, 150);
      this.stop = () => { clearInterval(iv); if (n !== sent) send({ act: "mash", n }); };
    },
    update() {},
  },
};
