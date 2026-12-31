"use strict";
/* Low Poly Studio - what the characters wear in a video (Create → Add → Cast): ep.outfits = {character: outfit}, missing = as usual
   (their own default, web/closet_web.py). Only somebody whose model has no clothes of its own has this. Pictures come only from
   the closet's addresses. The studio proposes and never writes a choice by itself.
   o = {ep, root, clean() = the video as it would be saved, id(), undoPoint(), redraw(), loaded() = what is usual is known now} */
function wearPanel(o) {
  const ep = o.ep, asked = {}, ideas = {};                 // per character: proposed once by itself; the proposal that waits for an answer
  // "No thanks" and "As usual" by hand last over a reload: in this browser, by video (it's no part of the video)
  const NO = "lp_wear_no", noes = () => { try { return JSON.parse(localStorage.getItem(NO)) || {}; } catch { return {}; } }, mine = new Set(noes()[o.id()] || []);
  const saved = () => {
    if (!o.id() || !mine.size) return;                     // (a new video has no name yet: at its first save)
    const { [o.id()]: _, ...rest } = noes();
    localStorage.setItem(NO, JSON.stringify(Object.fromEntries([...Object.entries(rest).slice(-199), [o.id(), [...mine]]])));
  };
  const refuse = (cid) => { delete ideas[cid]; mine.add(cid); saved(); line(); };
  let d = { ok: false, characters: [], outfits: [] };
  const load = () => api("GET", "/api/closet").then((r) => {
    d = r;
    VT_USUAL = Object.fromEntries(d.characters.filter((c) => c.base === true && c.outfit).map((c) => [c.id, c.outfit]));
    VT_CLOSET = d.ok ? new Set(d.outfits.map((x) => x.id)) : null;
    if (o.root.isConnected) o.loaded();
  }, () => {});
  const who = (cid) => (d.ok && d.characters.find((c) => c.id === cid && c.base === true)) || null;
  const outfit = (id) => d.outfits.find((x) => x.id === id);
  const here = () => [mainId(ep), ...(ep.co_stars || [])].filter(who);
  const own = (cid) => ep.outfits?.[cid];
  const now = (cid) => own(cid) || who(cid).outfit;
  const picture = (cid, id) => { const p = outfit(id)?.tried?.[cid]; return p?.front || p?.close || p?.back || ""; };
  const pic = (cid, id) => (picture(cid, id) ? `<img src="${esc(picture(cid, id))}" alt="" loading="lazy">` : '<span class="wr-none">No picture yet</span>');
  const nameOf = (id) => outfit(id)?.name || "";

  const put = (cid, id) => {
    if ((own(cid) || "") === (id || "")) return;
    o.undoPoint();
    if (id) ep.outfits = { ...ep.outfits, [cid]: id };
    else { const { [cid]: _, ...rest } = ep.outfits; if (Object.keys(rest).length) ep.outfits = rest; else delete ep.outfits; }
    delete ideas[cid];
    o.redraw();
    line();
  };
  // what they wear, for their row in Cast; "" = their clothes are part of their model
  const html = (cid) => {
    if (!who(cid)) return "";
    const gone = own(cid) && !outfit(own(cid)), id = gone ? who(cid).outfit : now(cid);
    return `<div class="wr" data-wr-of="${esc(cid)}">${pic(cid, id)}<div><span>Wears <b>${esc(nameOf(id) || "something plain")}</b></span>
      <span class="muted small">${gone ? "What was picked isn't in the closet any more" : own(cid) ? "in this video" : "as usual"}</span>
      <button class="small-btn" data-wear="${esc(cid)}">Change</button></div></div>`;
  };
  const propose = (cid) => api("POST", "/api/closet/propose", { character: cid, episode: o.clean() }).then((r) => (r.outfit && outfit(r.outfit) ? r : null), () => null);

  const change = async (cid) => {
    await load();                                          // (something may have been fitted or deleted meanwhile)
    if (!who(cid)) return o.redraw();
    const usual = who(cid).outfit, tried = d.outfits.filter((x) => picture(cid, x.id));
    const card = (id, title, about, on) => `<button class="wr-card ${on ? "on" : ""}" data-pick="${esc(id)}" aria-pressed="${on}">${pic(cid, id || usual)}<b>${esc(title)}</b>${about ? `<span class="muted small">${esc(about)}</span>` : ""}</button>`;
    const got = await openModal({ title: `What does ${who(cid).name} wear?`, wide: true,
      body: `<div class="wr-grid"><div class="wr-fit" hidden></div>${card("", "As usual", nameOf(usual), !own(cid))}${tried.map((x) => card(x.id, x.name, "", own(cid) === x.id)).join("")}</div>
        <p class="muted small">More clothes: <a href="#characters/closet">the Closet</a>. What you pick is only for this video.</p>`,
      buttons: [{ label: "Cancel", value: null }],
      onOpen: (m, close) => {
        m.addEventListener("click", (e) => { const b = e.target.closest("[data-pick]"); if (b) close(b.dataset.pick); if (e.target.closest("a")) close(null); });
        propose(cid).then((r) => {
          const box = $(".wr-fit", m);
          if (!r || !box) return;                          // (nothing clear: nothing is said)
          box.outerHTML = card(r.outfit, "Fits this video", `${r.name}. ${r.why}`, false);
        });
      } });
    if (got === "") refuse(cid);                           // as usual, by hand: that's a choice too
    if (got !== null) put(cid, got);
  };

  // one line above the editor, after the shots were made: only for who has no choice of their own, once each
  const line = () => {
    const box = $("#ve-wear", o.root);
    if (!box) return;
    const html = Object.entries(ideas).filter(([cid]) => here().includes(cid) && !own(cid)).map(([cid, r]) => `<div class="wr-line">${picture(cid, r.outfit) ? `<img src="${esc(picture(cid, r.outfit))}" alt="">` : ""}
      <span>${esc(r.why)}. ${esc(who(cid)?.name || "")} could wear <b>${esc(r.name)}</b>.</span>
      <button class="small-btn" data-wear-yes="${esc(cid)}">Wear it</button><button class="ghost small-btn" data-wear-no="${esc(cid)}">No thanks</button></div>`).join("");
    if (box.wrHtml !== html) box.innerHTML = box.wrHtml = html;
  };
  const suggest = async () => {
    for (const cid of here()) {
      if (asked[cid] || own(cid) || mine.has(cid)) continue;
      asked[cid] = true;
      const r = await propose(cid);
      if (r && !own(cid) && !mine.has(cid) && r.outfit !== now(cid) && o.root.isConnected) { ideas[cid] = r; line(); }
    }
  };
  const click = guard(async (e) => {
    const b = e.target.closest("[data-wear], [data-wear-yes], [data-wear-no]");
    if (!b) return;
    const { wear, wearYes, wearNo } = b.dataset;
    if (wear) return change(wear);
    if (wearYes && ideas[wearYes]) return put(wearYes, ideas[wearYes].outfit);
    if (wearNo) refuse(wearNo);
  });
  load();
  return { html, click, suggest, line, saved };
}
