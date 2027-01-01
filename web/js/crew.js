/* ---- the local crew (Settings -> AI models; web/crew_web.py): name, job, model, and the notes on your taste */
const crewNote = (t) => esc(t.replace(/^They /, "You ").replace("their usual", "your usual"));      // the AI reads "They ..."
async function crewList(box, crew) {
  try { crew = crew || (await api("GET", "/api/crew")).crew; }
  catch (e) { box.innerHTML = `<span class="muted">The crew couldn't be read: ${esc(e.message)}</span>`; return; }
  if (!box.isConnected) return;
  box.innerHTML = crew.map((c) => `<div style="padding:8px 0">
    <b>${esc(c.name)}</b> <span class="muted">${esc(c.does)} · ${esc(c.model)}</span>
    ${c.notes.map((n) => `<div class="row" style="gap:8px;align-items:center"><span style="flex:1;min-width:0;overflow-wrap:anywhere">${crewNote(n.text)}</span>
      <button type="button" class="btn small" data-crew="${esc(c.role)}" data-note="${esc(n.id)}" aria-label="Remove this note: ${crewNote(n.text)}">Remove</button></div>`).join("")}
  </div>`).join("") + (crew.some((c) => c.notes.length) ? "" : `<p class="muted small">Nothing to remember yet, so the switch changes very little. The notes come from what you mark as good: on <a href="#videos">Videos</a>, More → "This is a good method video"; on <a href="#assets">Assets</a>, open a prop → "It looks right".</p>`);
  for (const b of box.querySelectorAll("[data-crew]")) b.onclick = async () => {
    if (!await uiConfirm("Remove this note? It won't come back.", { ok: "Remove" })) return;
    b.disabled = true;
    try { await crewList(box, (await api("DELETE", "/api/crew", { role: b.dataset.crew, id: b.dataset.note })).crew); }
    catch (e) { b.disabled = false; toast(e.message, true); }
  };
}
