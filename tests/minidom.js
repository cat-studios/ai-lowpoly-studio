// A page small enough for the tests, for Node: innerHTML makes real elements with fields that hold their values, selectors
// (tag #id .class [attr=value] :checked :not() and "a b", "a > b"), and events that bubble. Only what the studio's pages use.
const VOID = new Set(["input", "img", "br", "hr", "source", "path", "line", "circle", "polygon", "rect"]);
const unescaped = (s) => s.replace(/&(amp|lt|gt|quot|#39);/g, (_, k) => ({ amp: "&", lt: "<", gt: ">", quot: '"', "#39": "'" }[k]));
const kebab = (s) => s.replace(/[A-Z]/g, (c) => "-" + c.toLowerCase());

class El {
  constructor(tag = "div") {
    this.tagName = tag.toUpperCase(); this.attrs = {}; this.kids = []; this.parentNode = null; this.on = {}; this.style = {};
    this.dataset = new Proxy({}, { get: (_, k) => (typeof k === "string" ? this.attrs["data-" + kebab(k)] : undefined), has: (_, k) => "data-" + kebab(String(k)) in this.attrs,
      set: (_, k, v) => { this.attrs["data-" + kebab(k)] = String(v); return true; }, deleteProperty: (_, k) => delete this.attrs["data-" + kebab(k)] });
    const list = () => (this.attrs.class || "").split(/\s+/).filter(Boolean), put = (a) => { this.attrs.class = a.join(" "); };
    this.classList = { contains: (c) => list().includes(c), add: (...c) => put([...new Set([...list(), ...c])]), remove: (...c) => put(list().filter((x) => !c.includes(x))),
      toggle: (c, on = !list().includes(c)) => { on ? this.classList.add(c) : this.classList.remove(c); return on; } };
  }
  get parentElement() { return this.parentNode; }
  get nodeName() { return this.tagName; }
  get className() { return this.attrs.class || ""; } set className(v) { this.attrs.class = v; }
  get children() { return this.kids.filter((k) => k instanceof El); }
  get isConnected() { return this === document.body || !!this.parentNode?.isConnected; }
  setAttribute(k, v) { this.attrs[k] = String(v); } getAttribute(k) { return this.attrs[k] ?? null; } removeAttribute(k) { delete this.attrs[k]; } hasAttribute(k) { return k in this.attrs; }
  get textContent() { return this.kids.map((k) => (k instanceof El ? k.textContent : k)).join(""); }
  set textContent(v) { this.empty(); if (String(v)) this.kids = [String(v)]; }
  get innerText() { return this.textContent; }
  empty() { this.kids.forEach((k) => { if (k instanceof El) k.parentNode = null; }); this.kids = []; }
  get innerHTML() { return this.kids.map((k) => (k instanceof El ? k.outerHTML : k)).join(""); }
  get outerHTML() { const t = this.tagName.toLowerCase(); return `<${t}${Object.entries(this.attrs).map(([k, v]) => ` ${k}="${v}"`).join("")}>${VOID.has(t) ? "" : `${this.innerHTML}</${t}>`}`; }
  set innerHTML(html) { this.empty(); this.fill(html); watchers.forEach((w) => w.el === this && w.fn()); }
  fill(html) {
    const at = [this], add = (k) => { const p = at.at(-1); if (k instanceof El) k.parentNode = p; p.kids.push(k); };
    let last = 0;
    for (const m of String(html).matchAll(/<(\/?)([a-z][a-z0-9]*)((?:\s+[^\s=>"'/]+(?:\s*=\s*(?:"[^"]*"|'[^']*'|[^\s>]+))?)*)\s*(\/?)>/gi)) {
      if (m.index > last) add(unescaped(html.slice(last, m.index)));
      last = m.index + m[0].length;
      const tag = m[2].toLowerCase();
      if (m[1]) { const k = at.findLastIndex((e) => e.tagName === m[2].toUpperCase()); if (k > 0) at.length = k; continue; }
      const e = new El(tag);
      for (const a of m[3].matchAll(/([^\s=]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+)))?/g)) e.attrs[a[1]] = unescaped(a[2] ?? a[3] ?? a[4] ?? "");
      add(e);
      if (!VOID.has(tag) && !m[4]) at.push(e);
    }
    if (last < String(html).length) add(unescaped(String(html).slice(last)));
  }
  insertAdjacentHTML(where, html) { const t = new El(); t.fill(html); t.kids.slice().forEach((k) => (k instanceof El ? this.appendChild(k) : this.kids.push(k))); }
  append(...x) { x.forEach((k) => (k instanceof El ? this.appendChild(k) : this.kids.push(String(k)))); }
  appendChild(k) { k.remove(); k.parentNode = this; this.kids.push(k); return k; }
  replaceChildren(...x) { this.empty(); this.append(...x); }
  remove() { const p = this.parentNode; if (p) { p.kids = p.kids.filter((k) => k !== this); this.parentNode = null; } }
  contains(x) { for (; x; x = x.parentNode) if (x === this) return true; return false; }
  // fields
  get type() { const t = this.tagName; return t === "SELECT" ? "select-one" : t === "TEXTAREA" ? "textarea" : t === "INPUT" ? this.attrs.type || "text" : this.attrs.type || ""; }
  get name() { return this.attrs.name || ""; } get id() { return this.attrs.id || ""; } get placeholder() { return this.attrs.placeholder || ""; }
  get options() { return this.tagName === "SELECT" ? this.querySelectorAll("option") : undefined; }
  get defaultSelected() { return "selected" in this.attrs; } get defaultChecked() { return "checked" in this.attrs; }
  get defaultValue() { return this.tagName === "TEXTAREA" ? this.textContent : this.attrs.value ?? ""; }
  get value() {
    if (this._v !== undefined) return this._v;
    const o = this.options;
    if (!o) return this.tagName === "OPTION" ? this.attrs.value ?? this.textContent : this.defaultValue;
    const s = o.find((x) => x.defaultSelected) || o[0];
    return s ? s.value : "";
  }
  set value(v) { v = String(v); if (this.options && !this.options.some((o) => o.value === v)) v = ""; this._v = v; }
  get checked() { return this._c ?? this.defaultChecked; }
  set checked(v) {
    if (v && this.type === "radio") { let r = this; while (r.parentNode) r = r.parentNode; r.querySelectorAll("input").forEach((x) => { if (x !== this && x.type === "radio" && x.name === this.name) x._c = false; }); }
    this._c = !!v;
  }
  // events
  addEventListener(k, f, o) { (this.on[k] ||= []).push([f, o === true || !!o?.capture]); }
  removeEventListener(k, f) { this.on[k] = (this.on[k] || []).filter(([g]) => g !== f); }
  dispatchEvent(e) {
    const path = [];
    for (let n = this; n; n = n.parentNode) path.push(n);
    let stop = false;
    Object.assign(e, { target: this, preventDefault() { e.defaultPrevented = true; }, stopPropagation() { stop = true; }, stopImmediatePropagation() { stop = true; } });
    const run = (n, cap) => { e.currentTarget = n; (n.on[e.type] || []).filter(([, c]) => c === cap).forEach(([f]) => f(e)); if (!cap && n["on" + e.type]) n["on" + e.type](e); };
    for (const n of [...path].reverse()) { if (stop) return; run(n, true); }
    for (const n of path) { if (stop) return; run(n, false); }
  }
  click() {
    if (this.disabled) return;
    if (this.type === "checkbox" || this.type === "radio") { this.checked = this.type === "radio" ? true : !this.checked; this.dispatchEvent({ type: "input" }); this.dispatchEvent({ type: "change" }); }
    this.dispatchEvent({ type: "click", detail: 1 });
  }
  focus() {}
  scrollIntoView() {}
  // finding
  matches(sel) { return parts(sel).some((s) => fits(this, s)); }
  closest(sel) { for (let n = this; n instanceof El; n = n.parentNode) if (n.matches(sel)) return n; return null; }
  querySelectorAll(sel) { const out = [], want = parts(sel), walk = (n) => n.children.forEach((k) => { if (want.some((s) => fits(k, s))) out.push(k); walk(k); }); walk(this); return out; }
  querySelector(sel) { return this.querySelectorAll(sel)[0] || null; }
}
for (const k of ["disabled", "hidden", "open"]) Object.defineProperty(El.prototype, k, { get() { return k in this.attrs; }, set(v) { if (v) this.attrs[k] = ""; else delete this.attrs[k]; } });

// "a, b" and "a b" are cut where no quote or bracket is open
const cut = (s, ch) => { const out = [""]; let d = 0, q = ""; for (const c of s) { if (q) q = c === q ? "" : q; else if (c === '"' || c === "'") q = c; else if ("([".includes(c)) d++; else if (")]".includes(c)) d--; if (!d && !q && c === ch) out.push(""); else out[out.length - 1] += c; } return out; };
const parts = (sel) => cut(sel, ",").map((s) => cut(s.trim().replace(/\s*>\s*/g, " > "), " ").filter(Boolean));
function one(e, s) {
  for (const m of s.matchAll(/:not\(([^)]*)\)|:(checked|disabled)|\[([\w-]+)(?:=(?:"([^"]*)"|'([^']*)'|([^\]]*)))?\]|#([\w-]+)|\.([\w-]+)|^([a-z][\w]*)/gi)) {
    const [, not, state, attr, a, b, c, id, cls, tag] = m, v = a ?? b ?? c;
    if (not !== undefined ? one(e, not) : state ? !e[state] : attr ? !(attr in e.attrs) || (v !== undefined && e.attrs[attr] !== v) : id ? e.id !== id : cls ? !e.classList.contains(cls) : tag && e.tagName !== tag.toUpperCase()) return false;
  }
  return true;
}
function fits(e, chain) {
  if (!one(e, chain.at(-1))) return false;
  const rest = chain.slice(0, -1);
  if (!rest.length) return true;
  if (rest.at(-1) === ">") return e.parentNode instanceof El && fits(e.parentNode, rest.slice(0, -1));
  for (let n = e.parentNode; n instanceof El; n = n.parentNode) if (fits(n, rest)) return true;
  return false;
}

const watchers = [];
globalThis.MutationObserver = class {
  constructor(fn) { this.fn = fn; }
  observe(el) { watchers.push({ el, fn: () => queueMicrotask(() => this.fn([], this)), me: this }); }
  disconnect() { watchers.splice(0, watchers.length, ...watchers.filter((w) => w.me !== this)); }
};
globalThis.document = new El("document");
document.body = document.appendChild(new El("body"));
document.createElement = (t) => new El(t);
document.getElementById = (id) => document.querySelector("#" + id);
document.body.innerHTML = '<main id="app"></main><div id="toast" hidden></div>';
globalThis.window = { addEventListener() {}, isSecureContext: false };
globalThis.location = { hash: "#videos" };
globalThis.localStorage = { getItem: () => null, setItem() {} };
globalThis.matchMedia = () => ({ matches: false });
