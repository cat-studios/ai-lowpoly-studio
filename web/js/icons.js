// Emoji in the page's labels -> line icons (ICON_SVG / EMOJI_ICON in icons_data.js, loaded first).
// Every text node the pages add is checked once by a MutationObserver, so labels written with emoji anywhere
// ("🎲 Make a Random Video", server messages, toasts) show one icon set at one size. Places that can't hold an
// icon (an <option>, a title / placeholder, the tab title) just lose the emoji. Unknown emoji are dropped.
const EMOJI_RX = /(?:[\u{1F000}-\u{1FAFF}\u{2600}-\u{27BF}\u{2B00}-\u{2BFF}\u{2300}-\u{23FF}\u{2190}-\u{21AA}\u{25B6}\u{25C0}][\u{FE0F}\u{200D}]?)+/gu;
const KEEP = new Set(["→", "←", "↑", "↓", "↳", "↔", "↕", "↗", "↘", "↙", "↖"]);   // arrows are punctuation here
const NO_ICON = new Set(["TEXTAREA", "SCRIPT", "STYLE", "OPTION", "TITLE", "svg", "CANVAS", "INPUT", "SELECT"]);

function iconSvg(name, cls) {
  const body = ICON_SVG[name];
  if (!body) return "";
  return `<svg class="ic${cls ? " " + cls : ""}" viewBox="0 0 24 24" aria-hidden="true">${body}</svg>`;
}

function _emojiParts(text) {
  // [{t: "text"} | {icon: name, dot: cls}]; consecutive emoji (a "✨⭐💫" burst) become one icon at most
  const out = [];
  let last = 0, m;
  EMOJI_RX.lastIndex = 0;
  while ((m = EMOJI_RX.exec(text))) {
    const run = [...m[0].replace(/[️‍]/g, "")];
    if (run.every(ch => KEEP.has(ch))) continue;
    if (m.index > last) out.push({ t: text.slice(last, m.index) });
    const ch = run.find(c => EMOJI_ICON[c]);
    if (ch) out.push({ icon: EMOJI_ICON[ch], dot: EMOJI_DOT[ch] || "" });
    last = m.index + m[0].length;
  }
  if (!out.length) return null;
  if (last < text.length) out.push({ t: text.slice(last) });
  return out;
}

function stripEmoji(s) {
  if (!s || typeof s !== "string") return s;
  return s.replace(EMOJI_RX, r => ([...r].every(ch => KEEP.has(ch)) ? r : "")).replace(/\s{2,}/g, " ").trim();
}

function _iconText(node) {
  const p = node.parentNode;
  if (!p || NO_ICON.has(p.nodeName) || p.closest && p.closest("svg, textarea, [data-noicon]")) {
    if (p && p.nodeName === "OPTION" || p && p.nodeName === "TITLE") {
      const s = stripEmoji(node.nodeValue);
      if (s !== node.nodeValue) node.nodeValue = s;
    }
    return;
  }
  const parts = _emojiParts(node.nodeValue);
  if (!parts) return;
  const frag = document.createDocumentFragment();
  parts.forEach((x, i) => {
    if (x.t != null) {
      // the space after a leading icon is the icon's gap (CSS), so a label starts on its own line
      let t = x.t;
      if (i > 0 && parts[i - 1].icon) t = t.replace(/^\s+/, "");
      if (parts[i + 1] && parts[i + 1].icon) t = t.replace(/\s+$/, "") + (t.trim() ? " " : "");
      if (t) frag.appendChild(document.createTextNode(t));
    } else {
      const tmp = document.createElement("span");
      const before = parts[i - 1] && parts[i - 1].t != null && parts[i - 1].t.trim();
      const after = parts[i + 1] && parts[i + 1].t != null && parts[i + 1].t.trim();
      const gap = after ? "gap-r" : before ? "gap-l" : "";   // the space between icon and label, from CSS
      tmp.innerHTML = iconSvg(x.icon, [x.dot ? "dot " + x.dot : "", gap].filter(Boolean).join(" "));
      if (tmp.firstChild) frag.appendChild(tmp.firstChild);
    }
  });
  p.replaceChild(frag, node);
}

function _iconAttrs(el) {
  for (const a of ["title", "placeholder", "aria-label", "alt"]) {
    const v = el.getAttribute && el.getAttribute(a);
    EMOJI_RX.lastIndex = 0;
    if (!v || !EMOJI_RX.test(v)) continue;
    EMOJI_RX.lastIndex = 0;
    const s = stripEmoji(v);
    if (s !== v) el.setAttribute(a, s);   // only on a real change: setting it again would wake the observer forever
  }
}

function iconify(root) {
  if (!root) return;
  if (root.nodeType === 3) return _iconText(root);
  if (root.nodeType !== 1 && root.nodeType !== 11) return;
  if (root.nodeType === 1) _iconAttrs(root);
  const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
  const texts = [];
  let n;
  while ((n = w.nextNode())) {
    if (n.nodeType === 3) { if (EMOJI_RX.test(n.nodeValue)) texts.push(n); EMOJI_RX.lastIndex = 0; }
    else _iconAttrs(n);
  }
  texts.forEach(_iconText);
}

(function watchIcons() {
  const start = () => {
    iconify(document.body);
    if (document.title) document.title = stripEmoji(document.title);
    new MutationObserver(list => {
      for (const m of list) {
        if (m.type === "characterData") iconify(m.target);
        else if (m.type === "attributes") _iconAttrs(m.target);
        else m.addedNodes.forEach(iconify);
      }
    }).observe(document.body, { childList: true, subtree: true, characterData: true,
      attributes: true, attributeFilter: ["title", "placeholder", "aria-label"] });
  };
  if (document.body) start(); else document.addEventListener("DOMContentLoaded", start);
})();
