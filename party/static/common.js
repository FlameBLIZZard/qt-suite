/* QT Party shared bits for the TV and the phone: avatars, live stream, clock, sounds. */
"use strict";
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

const AV = {
  SHAPES: ["blob", "box", "tri", "star", "ghost", "bean"],
  COLORS: ["#ff5d6c", "#ffc93d", "#c6ff3d", "#4dc3ff", "#d65bff", "#ff8a3d", "#5dffb0", "#ff9de2"],
  EYES: ["dots", "wide", "sleepy", "wink", "angry", "stars"],
  MOUTHS: ["grin", "o", "flat", "teeth", "tongue", "smirk"],
  body: {
    blob: "M50 8c22 0 40 15 40 39 0 26-15 45-40 45S10 74 10 48C10 23 28 8 50 8z",
    box: "M22 12h56a10 10 0 0 1 10 10v58a10 10 0 0 1-10 10H22a10 10 0 0 1-10-10V22a10 10 0 0 1 10-10z",
    tri: "M50 8c4 0 7 2 9 6l31 62c3 7-1 14-9 14H19c-8 0-12-7-9-14l31-62c2-4 5-6 9-6z",
    star: "M50 6l12 25 27 3-20 19 6 27-25-14-25 14 6-27-20-19 27-3z",
    ghost: "M50 8c21 0 36 16 36 38v44l-9-7-9 7-9-7-9 7-9-7-9 7-9-7-9 7V46C14 24 29 8 50 8z",
    bean: "M35 10c18-6 42 2 50 22 9 22 2 47-19 56-22 9-48-1-54-24-5-21 4-47 23-54z",
  },
  eyes(k) {
    const L = 38, R = 62, Y = 46;
    switch (k) {
      case "wide": return `<g class="eye"><circle cx="${L}" cy="${Y}" r="9" fill="#fff" stroke="#000" stroke-width="3.5"/><circle cx="${L + 1}" cy="${Y + 1}" r="4"/><circle cx="${R}" cy="${Y}" r="9" fill="#fff" stroke="#000" stroke-width="3.5"/><circle cx="${R + 1}" cy="${Y + 1}" r="4"/></g>`;
      case "sleepy": return `<g class="eye" fill="none" stroke="#000" stroke-width="4.5" stroke-linecap="round"><path d="M${L - 7} ${Y}q7 6 14 0"/><path d="M${R - 7} ${Y}q7 6 14 0"/></g>`;
      case "wink": return `<g class="eye"><circle cx="${L}" cy="${Y}" r="5.5"/><path d="M${R - 7} ${Y + 1}q7-7 14 0" fill="none" stroke="#000" stroke-width="4.5" stroke-linecap="round"/></g>`;
      case "angry": return `<g class="eye"><circle cx="${L}" cy="${Y + 2}" r="5"/><circle cx="${R}" cy="${Y + 2}" r="5"/><path d="M${L - 9} ${Y - 9}l14 6M${R + 9} ${Y - 9}l-14 6" stroke="#000" stroke-width="4.5" stroke-linecap="round"/></g>`;
      case "stars": return `<g class="eye" fill="#fff" stroke="#000" stroke-width="2.5" stroke-linejoin="round"><path d="M${L} ${Y - 9}l3 6 6 1-4.5 4 1 6.5-5.5-3-5.5 3 1-6.5-4.5-4 6-1z"/><path d="M${R} ${Y - 9}l3 6 6 1-4.5 4 1 6.5-5.5-3-5.5 3 1-6.5-4.5-4 6-1z"/></g>`;
      default: return `<g class="eye"><circle cx="${L}" cy="${Y}" r="5.5"/><circle cx="${R}" cy="${Y}" r="5.5"/></g>`;
    }
  },
  mouth(k) {
    const Y = 64;
    const s = `fill="none" stroke="#000" stroke-width="4.5" stroke-linecap="round" stroke-linejoin="round"`;
    switch (k) {
      case "o": return `<ellipse cx="50" cy="${Y + 2}" rx="5.5" ry="7" fill="#3a0d14" stroke="#000" stroke-width="3.5"/>`;
      case "flat": return `<path d="M41 ${Y + 2}h18" ${s}/>`;
      case "teeth": return `<path d="M38 ${Y - 2}h24c0 9-5 13-12 13s-12-4-12-13z" fill="#fff" stroke="#000" stroke-width="3.5" stroke-linejoin="round"/><path d="M50 ${Y - 2}v12" stroke="#000" stroke-width="2.5"/>`;
      case "tongue": return `<path d="M39 ${Y}q11 10 22 0" ${s}/><path d="M47 ${Y + 5}q3 8 7 0" fill="#ff5d8a" stroke="#000" stroke-width="3"/>`;
      case "smirk": return `<path d="M40 ${Y + 3}q12 3 19-5" ${s}/>`;
      default: return `<path d="M38 ${Y - 1}q12 12 24 0" ${s}/>`;
    }
  },
  svg(a, cls = "") {
    a = a || {};
    const d = AV.body[a.shape] || AV.body.blob;
    return `<svg class="av ${cls}" viewBox="-4 -4 112 112" aria-hidden="true"><path d="${d}" transform="translate(5 5)" fill="#000"/>` +
      `<path class="bod" d="${d}" fill="${esc(a.color || "#ffc93d")}" stroke="#000" stroke-width="5.5" stroke-linejoin="round"/>` +
      `<path d="M30 22q8-6 18-6" fill="none" stroke="#fff" stroke-opacity=".55" stroke-width="5" stroke-linecap="round"/>` +
      `<g class="face">${AV.eyes(a.eyes)}${AV.mouth(a.mouth)}</g></svg>`;
  },
  random() {
    const pick = l => l[Math.floor(Math.random() * l.length)];
    return { shape: pick(AV.SHAPES), color: pick(AV.COLORS), eyes: pick(AV.EYES), mouth: pick(AV.MOUTHS) };
  },
};

/* server clock: views carry the server's `now`, timers carry absolute `end` */
const Clock = {
  off: 0,
  sync(serverNow) { if (serverNow) this.off = serverNow - Date.now() / 1000; },
  now() { return Date.now() / 1000 + this.off; },
  left(t) { return t ? Math.max(0, t.end - this.now()) : 0; },
};

/* live stream with auto-reconnect */
function liveStream(url, on) {
  let es = null, dead = false, tries = 0;
  const open = () => {
    if (dead) return;
    es = new EventSource(url);
    es.addEventListener("open", () => { tries = 0; on.status && on.status(true); });
    es.addEventListener("state", e => { const v = JSON.parse(e.data); Clock.sync(v.now); on.state(v); });
    es.addEventListener("ink", e => on.ink && on.ink(JSON.parse(e.data)));
    es.addEventListener("gone", e => { dead = true; es.close(); on.gone && on.gone(JSON.parse(e.data)); });
    es.addEventListener("error", () => {
      on.status && on.status(false);
      if (es.readyState === 2) { es.close(); setTimeout(open, Math.min(4000, 600 * ++tries)); }
    });
  };
  open();
  return { close() { dead = true; es && es.close(); } };
}

async function post(url, body) {
  const r = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
  let j = {};
  try { j = await r.json(); } catch (e) { /* empty */ }
  if (!r.ok) j.ok = false;
  j.status = r.status;
  return j;
}

/* tiny synth: no sound files to ship */
const Sfx = {
  ctx: null, on: true,
  init() { if (!this.ctx) { try { this.ctx = new (window.AudioContext || window.webkitAudioContext)(); } catch (e) { this.on = false; } } if (this.ctx && this.ctx.state === "suspended") this.ctx.resume(); },
  tone(f, d = .12, type = "square", vol = .08, when = 0, slide = 0) {
    if (!this.on || !this.ctx) return;
    const t = this.ctx.currentTime + when, o = this.ctx.createOscillator(), g = this.ctx.createGain();
    o.type = type; o.frequency.setValueAtTime(f, t);
    if (slide) o.frequency.exponentialRampToValueAtTime(Math.max(30, f * slide), t + d);
    g.gain.setValueAtTime(vol, t); g.gain.exponentialRampToValueAtTime(.0001, t + d);
    o.connect(g).connect(this.ctx.destination); o.start(t); o.stop(t + d + .02);
  },
  play(k) {
    const T = (...a) => this.tone(...a);
    switch (k) {
      case "join": T(520, .09, "square", .07); T(780, .12, "square", .07, .07); break;
      case "leave": T(400, .2, "triangle", .07, 0, .5); break;
      case "start": [392, 523, 659, 784].forEach((f, i) => T(f, .14, "square", .06, i * .08)); break;
      case "tick": T(1200, .04, "square", .04); break;
      case "correct": [660, 880, 1320].forEach((f, i) => T(f, .12, "triangle", .1, i * .07)); break;
      case "close": T(500, .1, "sawtooth", .05); T(560, .1, "sawtooth", .05, .1); break;
      case "wrong": T(180, .25, "sawtooth", .07, 0, .7); break;
      case "points": T(988, .06, "square", .05); T(1319, .12, "square", .05, .06); break;
      case "card": T(300, .08, "triangle", .1, 0, 1.8); break;
      case "truth": [523, 659, 784, 1047].forEach((f, i) => T(f, .2, "triangle", .1, i * .09)); break;
      case "zap": T(1400, .15, "sawtooth", .06, 0, .2); break;
      case "pop": T(700, .06, "sine", .12, 0, 1.6); break;
      case "fanfare": [523, 523, 659, 784, 659, 784, 1047].forEach((f, i) => T(f, .18, "square", .06, i * .12)); break;
      case "hint": T(880, .08, "sine", .08); T(660, .1, "sine", .08, .08); break;
    }
  },
};

/* confetti on a canvas that covers the screen */
function confetti(n = 140) {
  const c = document.createElement("canvas");
  c.className = "confetti";
  document.body.appendChild(c);
  const x = c.getContext("2d"), W = c.width = innerWidth, H = c.height = innerHeight;
  const cols = AV.COLORS, bits = [];
  for (let i = 0; i < n; i++) bits.push({ x: W / 2 + (Math.random() - .5) * W * .3, y: H * .35, vx: (Math.random() - .5) * 22, vy: -Math.random() * 20 - 6, r: Math.random() * 6.28, s: 8 + Math.random() * 10, c: cols[i % cols.length], vr: (Math.random() - .5) * .4 });
  let f = 0;
  (function step() {
    x.clearRect(0, 0, W, H);
    for (const b of bits) {
      b.vy += .55; b.vx *= .985; b.x += b.vx; b.y += b.vy; b.r += b.vr;
      x.save(); x.translate(b.x, b.y); x.rotate(b.r); x.fillStyle = b.c; x.strokeStyle = "#000"; x.lineWidth = 2.5;
      x.fillRect(-b.s / 2, -b.s / 4, b.s, b.s / 2); x.strokeRect(-b.s / 2, -b.s / 4, b.s, b.s / 2); x.restore();
    }
    if (++f < 200) requestAnimationFrame(step); else c.remove();
  })();
}

/* replays the drawing op log onto a canvas (TV and guessers' phones) */
class InkCanvas {
  constructor(canvas) { this.c = canvas; this.x = canvas.getContext("2d"); this.strokes = []; this.turn = null; this.fit(); }
  fit() {
    const r = this.c.getBoundingClientRect(), dpr = Math.min(2, devicePixelRatio || 1);
    if (!r.width) return;
    this.c.width = Math.round(r.width * dpr); this.c.height = Math.round(r.width * .75 * dpr);
    this.redraw();
  }
  feed(msg) {
    if (msg.turn !== this.turn) { this.turn = msg.turn; this.strokes = []; this.redraw(); }
    if (msg.from === 0 && this.strokes.length) { this.strokes = []; this.redraw(); }
    for (const op of msg.ops) this.op(op, true);
  }
  reset() { this.strokes = []; this.redraw(); }
  op(op, live) {
    const k = op[0];
    if (k === "b") { this.strokes.push({ c: op[1], w: op[2], p: [op[3], op[4]] }); if (live) this.seg(this.strokes.at(-1), 0); }
    else if (k === "m") { const s = this.strokes.at(-1); if (!s) return; const from = s.p.length / 2 - 1; s.p.push(...op.slice(1)); if (live) this.seg(s, from); }
    else if (k === "u") { this.strokes.pop(); this.redraw(); }
    else if (k === "c") { this.strokes = []; this.redraw(); }
  }
  seg(s, from) {
    const x = this.x, W = this.c.width, H = this.c.height, p = s.p;
    x.lineCap = x.lineJoin = "round"; x.strokeStyle = s.c; x.fillStyle = s.c; x.lineWidth = s.w * W / 1000;
    if (p.length === 2) { x.beginPath(); x.arc(p[0] * W, p[1] * H, x.lineWidth / 2, 0, 7); x.fill(); return; }
    x.beginPath(); x.moveTo(p[from * 2] * W, p[from * 2 + 1] * H);
    for (let i = from + 1; i < p.length / 2; i++) x.lineTo(p[i * 2] * W, p[i * 2 + 1] * H);
    x.stroke();
  }
  redraw() {
    this.x.fillStyle = "#fff8ec"; this.x.fillRect(0, 0, this.c.width, this.c.height);
    for (const s of this.strokes) this.seg(s, 0);
  }
}

/* zap stimulus (phone) and its preview (TV results) */
function zapStim(s) {
  if (!s) return "";
  if (s.bg) return `<div class="zs bg" style="background:${esc(s.bg)}"></div>`;
  if (s.word) return `<div class="zs word" style="color:${esc(s.ink)}">${esc(s.word)}</div>`;
  if (s.shape) {
    const P = { star: "M50 6l12 25 27 3-20 19 6 27-25-14-25 14 6-27-20-19 27-3z", circle: "M50 10a40 40 0 1 1 0 80a40 40 0 1 1 0-80z", square: "M14 14h72v72H14z", triangle: "M50 10l42 76H8z", heart: "M50 86C20 64 8 48 8 32 8 18 19 9 31 9c9 0 15 5 19 12 4-7 10-12 19-12 12 0 23 9 23 23 0 16-12 32-42 54z" };
    return `<div class="zs shape"><svg viewBox="-4 -4 108 108"><path d="${P[s.shape]}" fill="${esc(s.fill)}" stroke="#000" stroke-width="6" stroke-linejoin="round"/></svg></div>`;
  }
  if (s.dots) {
    const pos = [[50, 50], [25, 25], [75, 75], [75, 25], [25, 75], [25, 50], [75, 50], [50, 25], [50, 75]];
    const pick = { 2: [1, 2], 3: [1, 0, 2], 4: [1, 2, 3, 4], 5: [0, 1, 2, 3, 4], 6: [1, 2, 3, 4, 5, 6], 7: [0, 1, 2, 3, 4, 5, 6] }[s.dots] || [0];
    return `<div class="zs dots"><svg viewBox="0 0 100 100">${pick.map(i => `<circle cx="${pos[i][0]}" cy="${pos[i][1]}" r="9" fill="#fff8ec" stroke="#000" stroke-width="3"/>`).join("")}</svg></div>`;
  }
  return "";
}
