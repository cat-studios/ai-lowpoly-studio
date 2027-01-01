// The one browser our own checks may start: the small chrome-headless-shell that HyperFrames keeps on this PC, with ONE fixed profile
// (build/test_browser). Never Edge or another installed browser: many starts with new profiles seem to have locked the user out of Windows
// (2027-01-01). Nothing is downloaded. It hangs on a pipe to us, so it also closes when this script is stopped.
import { spawn } from "node:child_process";
import { existsSync, mkdirSync, readdirSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";

const HOME = join(homedir(), ".cache", "hyperframes", "chrome", "chrome-headless-shell"), EXE = ["chrome-headless-shell-win64", "chrome-headless-shell.exe"];

/** The newest version that is there, null = none. */
export function find(home = HOME) {
  const no = (v) => v.replace(/^\D*\d*-/, "").split(".").map(Number);
  const all = (existsSync(home) ? readdirSync(home) : []).filter((v) => existsSync(join(home, v, ...EXE)))
    .sort((a, b) => no(b).reduce((d, x, i) => d || x - (no(a)[i] || 0), 0));
  return all.length ? join(home, all[0], ...EXE) : null;
}

/** What is said to a started browser over its pipe -> { send(method, params, session), close() }. No answer within `limit` ms = it is stopped and every
    send answers { error }, so nobody waits for ever. */
export function talk(b, limit = 90000) {
  const wait = new Map(), closed = { error: { message: "the test browser closed" } };
  let n = 0, left = Buffer.alloc(0), over = false;
  const gone = new Promise((r) => { b.once("exit", r); b.once("error", r); });
  gone.then(() => { over = true; for (const w of [...wait.values()]) w(closed); });
  process.once("exit", () => b.kill());
  b.stdio[3].on("error", () => {});
  b.stdio[4].on("error", () => {});
  b.stdio[4].on("data", (d) => {
    left = Buffer.concat([left, d]);
    for (let i; (i = left.indexOf(0)) >= 0; left = left.subarray(i + 1)) { const m = JSON.parse(left.subarray(0, i)); wait.get(m.id)?.(m); }
  });
  const send = (method, params = {}, session = undefined) => new Promise((r) => {
    if (over) { r(closed); return; }
    const id = ++n, t = setTimeout(() => { wait.get(id)?.({ error: { message: `the test browser didn't answer (${method})` } }); b.kill(); }, limit);
    wait.set(id, (m) => { clearTimeout(t); wait.delete(id); r(m); });
    b.stdio[3].write(`${JSON.stringify({ id, method, params, ...(session && { sessionId: session }) })}\0`);
  });
  const close = async () => { const t = setTimeout(() => b.kill(), 5000); send("Browser.close"); await gone; clearTimeout(t); };
  return { send, close };
}

/** An empty page in it -> { send(method, params), close() }. Close it in a `finally`. */
export async function open(size = "1080,1920") {
  const exe = find();
  if (!exe) throw new Error("The test browser isn't on this PC. It comes with HyperFrames (npx hyperframes), which the studio uses for phone lock screens. No other browser is started.");
  const profile = join(import.meta.dirname, "..", "build", "test_browser");
  mkdirSync(profile, { recursive: true });
  const { send, close } = talk(spawn(exe, ["--remote-debugging-pipe", `--user-data-dir=${profile}`, `--window-size=${size}`, "--no-first-run", "--disable-extensions", "--disable-sync",
    "--disable-background-networking", "--password-store=basic", "--ignore-gpu-blocklist", "about:blank"], { stdio: ["ignore", "ignore", "ignore", "pipe", "pipe"], windowsHide: true }));
  const page = (await send("Target.getTargets")).result?.targetInfos.find((t) => t.type === "page");
  const to = page && (await send("Target.attachToTarget", { targetId: page.targetId, flatten: true })).result?.sessionId;
  if (!to) { await close(); throw new Error("The test browser opened no page. Is another check still using it?"); }
  return { send: (method, params) => send(method, params, to), close };
}
