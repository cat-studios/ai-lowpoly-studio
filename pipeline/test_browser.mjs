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

/** An empty page in it -> { send(method, params), close() }. Close it in a `finally`. */
export async function open(size = "1080,1920") {
  const exe = find();
  if (!exe) throw new Error("The test browser isn't on this PC. It comes with HyperFrames (npx hyperframes), which the studio uses for phone lock screens. No other browser is started.");
  const profile = join(import.meta.dirname, "..", "build", "test_browser"), wait = new Map();
  mkdirSync(profile, { recursive: true });
  const b = spawn(exe, ["--remote-debugging-pipe", `--user-data-dir=${profile}`, `--window-size=${size}`, "--no-first-run", "--disable-extensions", "--disable-sync",
    "--disable-background-networking", "--password-store=basic", "--ignore-gpu-blocklist", "about:blank"], { stdio: ["ignore", "ignore", "ignore", "pipe", "pipe"], windowsHide: true });
  let n = 0, left = Buffer.alloc(0), session;
  const gone = new Promise((r) => { b.once("exit", r); b.once("error", r); });
  gone.then(() => { for (const w of wait.values()) w({ error: { message: "the test browser closed" } }); });
  process.once("exit", () => b.kill());
  b.stdio[3].on("error", () => {});
  b.stdio[4].on("data", (d) => {
    left = Buffer.concat([left, d]);
    for (let i; (i = left.indexOf(0)) >= 0; left = left.subarray(i + 1)) { const m = JSON.parse(left.subarray(0, i)); wait.get(m.id)?.(m); wait.delete(m.id); }
  });
  const send = (method, params = {}, to = session) => new Promise((r) => {
    if (b.exitCode !== null) { r({ error: { message: "the test browser closed" } }); return; }
    wait.set(++n, r); b.stdio[3].write(`${JSON.stringify({ id: n, method, params, ...(to && { sessionId: to }) })}\0`);
  });
  const close = async () => { const t = setTimeout(() => b.kill(), 5000); send("Browser.close", {}, ""); await gone; clearTimeout(t); };
  try {
    const page = (await send("Target.getTargets")).result?.targetInfos.find((t) => t.type === "page");
    if (!page) throw new Error("The test browser opened no page. Is another check still using it?");
    session = (await send("Target.attachToTarget", { targetId: page.targetId, flatten: true })).result.sessionId;
  } catch (e) { await close(); throw e; }
  return { send, close };
}
