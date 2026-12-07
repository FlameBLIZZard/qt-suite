/* VOLT 3.3 (30-round loop, Dec 2026): send a finished download to the phone through Beam.
   Adds a phone button to finished rows (wraps updateRow from the main script). */
(() => {
  const PH = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="6" y="2.5" width="12" height="19" rx="3"/><path d="M12 7v7m-3-3 3 3 3-3"/></svg>';
  const _updateRow = window.updateRow;
  if (typeof _updateRow !== "function") return;
  window.updateRow = (el, j) => {
    _updateRow(el, j);
    const acts = el.querySelector(".acts");
    if (!acts || j.state !== "done" || j.exists === false || acts.querySelector("[data-ph]")) return;
    const b = document.createElement("button");
    b.className = "icon tophone"; b.dataset.ph = j.id; b.innerHTML = PH;
    b.title = "Send to phone (through Beam)"; b.setAttribute("aria-label", "Send to phone");
    const x = acts.querySelector("[data-x]"); x ? acts.insertBefore(b, x) : acts.appendChild(b);
  };
  document.addEventListener("click", e => {
    const b = e.target.closest("[data-ph]"); if (!b || b.disabled) return;
    e.stopPropagation();
    b.disabled = true; b.classList.remove("sent", "fly"); void b.offsetWidth; b.classList.add("fly");
    api("/api/tophone/" + b.dataset.ph, {}).then(r => {
      b.classList.add("sent");
      toast(`Sent to Beam: ${r.name || "file"} is on your phone's Beam list`);
    }).catch(err => toast(err.message, { bad: true })).finally(() => setTimeout(() => { b.disabled = false; b.classList.remove("fly"); }, 900));
  }, true);
})();
