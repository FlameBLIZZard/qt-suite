/* QT Party: each mini-game's big-screen view. mount() builds the screen once per
   phase, update() fills in live bits. Uses helpers from tv.js (P, avOf, nameOf, tbar, secs). */
"use strict";
const head = (eyebrow, title, t) => `<div class="ghead"><div><div class="qt-eyebrow">${eyebrow}</div><h2 class="h2">${title}</h2></div>${tbar(t)}${secs(t)}</div>`;

const TVG = {
  /* ======================================================== Scrawl Brawl === */
  scrawl: {
    log: [], turn: null, canvas: null,
    doneList: v => v.game.view.got || [],
    mount(v, root) {
      const g = v.game, w = g.view, ph = g.phase;
      if (ph === "pick") {
        root.innerHTML = head(`Turn ${w.turn} of ${w.turns}`, "Choosing a word…", w.timer) +
          `<div class="pickwait"><div><div class="bob">${avOf(w.drawer)}</div><h1 class="h1">${nameOf(w.drawer)} is up!</h1><p class="sub">Get ready to guess on your phone.</p></div></div>`;
        return;
      }
      root.innerHTML = head(`Turn ${w.turn} of ${w.turns} · ${nameOf(w.drawer)} draws`, ph === "draw" ? "Guess the drawing!" : "Time's up!", w.timer) +
        `<div class="gbody"><div class="easel"><div class="frame"><canvas></canvas><div class="who-draws">${avOf(w.drawer)}${nameOf(w.drawer)}</div><div class="reveal-word"></div></div><div class="mask"></div></div><div class="feed"></div></div>`;
      this.canvas = new InkCanvas($("canvas", root));
      this.canvas.turn = this.turn;
      for (const op of this.log) this.canvas.op(op, false);
      this.canvas.redraw();
      this.feedSig = "";
    },
    update(v, root) {
      const w = v.game.view;
      if (w.ink_turn !== this.turn) { this.turn = w.ink_turn; this.log = []; this.canvas && this.canvas.reset(); }
      const m = $(".mask", root);
      if (m) {
        const prev = m.dataset.mask || "";
        const s = w.mask || "";
        m.innerHTML = [...s].map((ch, i) => ch !== "_" && ch !== " " && prev[i] === "_" ? `<span class="rev">${esc(ch)}</span>` : esc(ch)).join("");
        m.dataset.mask = s;
      }
      const f = $(".feed", root);
      if (f) {
        const sig = JSON.stringify(w.feed);
        if (sig !== this.feedSig) {
          this.feedSig = sig;
          f.innerHTML = w.feed.map(x => x.ok ? `<div class="g ok">${avOf(x.pid)}${nameOf(x.pid)} got it!</div>`
            : `<div class="g ${x.close ? "close" : ""}">${avOf(x.pid)}${esc(x.text)}${x.close ? " 🔥" : ""}</div>`).join("");
        }
      }
      if (w.word) $(".reveal-word", root).innerHTML = `<span>${esc(w.word)}</span>`;
    },
    ink(m) {
      if (m.turn !== this.turn) { this.turn = m.turn; this.log = []; this.canvas && this.canvas.reset(); }
      if (m.from === 0) this.log = [];
      this.log.push(...m.ops);
      if (this.canvas && this.canvas.c.isConnected) { this.canvas.turn = m.turn; for (const op of m.ops) this.canvas.op(op, true); }
    },
    resize() { if (this.canvas && this.canvas.c.isConnected) { this.canvas.fit(); this.canvas.strokes = []; for (const op of this.log) this.canvas.op(op, false); this.canvas.redraw(); } },
  },

  /* ======================================================== Fib Factory ==== */
  fib: {
    doneList: v => v.game.view.done || [],
    fact(w, answer) {
      const parts = esc(w.q).split("____");
      return `<div class="fact">${parts[0]}<span class="blank ${answer ? "fill" : ""}">${answer ? esc(answer) : "&nbsp;"}</span>${parts[1] || ""}${w.mult > 1 ? `<span class="mult">×2</span>` : ""}</div>`;
    },
    mount(v, root) {
      const g = v.game, w = g.view, ph = g.phase;
      const title = { write: "Write a fib!", vote: "Find the truth!", reveal: "The big reveal", scores: "The big reveal" }[ph];
      root.innerHTML = head(`Round ${w.round} of ${w.rounds}`, title, w.timer) + `<div class="factbox">${this.fact(w, null)}</div>` +
        (ph === "write" ? `<p class="sub" style="text-align:center;margin-top:1.2em">Type a believable fake answer on your phone. Don't tell anyone!</p><div class="waitrow"></div>` : "") +
        (ph === "vote" ? `<div class="opts">${w.options.map(o => `<div class="opt">${esc(o)}</div>`).join("")}</div><div class="waitrow"></div>` : "") +
        (ph === "reveal" || ph === "scores" ? `<div class="cards"></div>` : "");
      this.nCards = -1;
    },
    update(v, root) {
      const g = v.game, w = g.view;
      const wr = $(".waitrow", root);
      if (wr) {
        const done = new Set(w.done || []);
        wr.innerHTML = g.pids.filter(P).map(p => `<div class="w ${done.has(p) ? "in" : ""}">${avOf(p)}<span>${nameOf(p)}</span></div>`).join("");
      }
      if (w.answer) $(".factbox", root).innerHTML = this.fact(w, w.answer);
      const cb = $(".cards", root);
      if (cb && w.cards && w.cards.length !== this.nCards) {
        this.nCards = w.cards.length;
        cb.innerHTML = [...w.cards].reverse().map(c => {
          const who = c.truth ? `<span class="lbl">The truth!</span>` : c.authors[0] === "house" ? `<span class="lbl">House fib</span>`
            : `<span class="by">${c.authors.map(a => avOf(a)).join("")}<span class="lbl">fib by ${c.authors.map(nameOf).join(" + ")}</span></span>`;
          return `<div class="rcard ${c.truth ? "truth" : "lie"} ${c.fresh ? "fresh" : ""}"><span class="txt">${esc(c.text)}</span>${who}<span class="faces">${c.voters.map(avOf).join("")}</span></div>`;
        }).join("");
      }
    },
  },

  /* ======================================================== Quick Zap ====== */
  zap: {
    doneList: v => Object.keys(v.game.view.in || v.game.view.res || {}),
    mount(v, root) {
      const g = v.game, w = g.view, ph = g.phase;
      const eb = w.final ? "Final round" : `Round ${w.round} of ${w.rounds}`;
      if (ph === "ready") {
        root.innerHTML = head(eb, "Get ready…", w.timer) + `<div class="rule"><div class="qt-eyebrow">The rule</div><h1 class="h1">${esc(w.rule)}</h1><p class="eyes">👀 Eyes on your phone, thumbs ready.</p></div>`;
      } else if (ph === "mash_ready") {
        root.innerHTML = head(eb, "MASH-OFF!", w.timer) + `<div class="rule"><h1 class="h1">Tap the button as fast as you can!</h1><p class="eyes">6 seconds. Every tap counts.</p></div>`;
      } else {
        const t = ph === "go" ? `<b>${esc(w.rule)}</b>` : ph === "result" ? "Results" : ph === "mash" ? "MASH! MASH! MASH!" : "Mash results";
        root.innerHTML = head(eb, t, ph === "mash" ? w.timer : null) + `<div class="gbody" style="flex-direction:column"><div class="lanes"></div>${ph === "result" ? `<div class="zcap"><span class="qt-eyebrow">The real one</span><div class="zprev">${zapStim(w.target)}</div></div>` : ""}</div>`;
      }
    },
    update(v, root) {
      const g = v.game, w = g.view, ph = g.phase, L = $(".lanes", root);
      if (!L) return;
      const pids = g.pids.filter(P);
      let rows;
      if (ph === "go") {
        rows = pids.map(p => { const h = (w.in || {})[p]; return { p, cls: h ? (h === "target" ? "" : "bad") : "waiting", fill: h === "target" ? 100 : 0, txt: h ? (h === "target" ? "✓ in" : "ZAPPED") : "…" }; });
      } else if (ph === "result") {
        const res = w.res || {};
        rows = pids.map(p => res[p] || { hit: "miss" }).map((r, i) => ({ p: pids[i], r }))
          .sort((a, b) => (a.r.hit === "target" ? a.r.ms : 1e9) - (b.r.hit === "target" ? b.r.ms : 1e9))
          .map(({ p, r }) => ({ p, cls: r.hit === "target" ? (r.fastest ? "first" : "") : "bad", fill: r.hit === "target" ? Math.max(8, 100 - (r.ms - 150) / 8) : 0,
            txt: r.hit === "target" ? `${r.ms} ms <small>+${r.pts}</small>` : r.hit === "miss" ? "too slow" : r.hit === "early" ? "jumped the gun!" : "fell for a fake!" }));
      } else {
        const m = w.mash || {}, top = Math.max(30, ...Object.values(m));
        rows = pids.map(p => ({ p, n: m[p] || 0 })).sort((a, b) => ph === "mash" ? 0 : b.n - a.n)
          .map((x, i) => ({ p: x.p, cls: ph === "mash_result" && i === 0 && x.n ? "first" : "", fill: x.n / top * 100, txt: x.n + " taps" }));
      }
      const sig = JSON.stringify(rows);
      if (sig === L.dataset.sig) return;
      L.dataset.sig = sig;
      const keep = {};
      $$(".lane", L).forEach(l => { keep[l.dataset.pid] = l; });
      L.innerHTML = rows.map(r => `<div class="lane ${r.cls}" data-pid="${r.p}" style="--c:${P(r.p).avatar.color}"><i class="fill" style="width:${keep[r.p] ? keep[r.p].querySelector(".fill").style.width : "0%"}"></i>${avOf(r.p)}<span class="nm">${nameOf(r.p)}</span><span class="ms">${r.txt}</span></div>`).join("");
      requestAnimationFrame(() => rows.forEach((r, i) => { const f = L.children[i]?.querySelector(".fill"); if (f) f.style.width = r.fill + "%"; }));
    },
  },
};
TVG.ink = m => TVG.scrawl.ink(m);
TVG.resize = () => TVG.scrawl.resize();
