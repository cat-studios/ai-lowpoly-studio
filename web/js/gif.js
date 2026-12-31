"use strict";
/* Low Poly Studio - GIF page. */

/* ------------------------------------------------------------------ GIF (video -> high-quality GIF)
   Added after the rest of the app: web/gif_web.py makes the API, pipeline/gif.py does the encoding. */
JOB_ICON.gif = "🎞";
PAGES.gif = pageGif;

const GIF_LABELS = {
  width: { 0: "Original size (best)", 720: "720 px wide", 540: "540 px wide", 360: "360 px wide" },
  fps: { 0: "Same as the video (max 50)", 30: "30 fps", 24: "24 fps", 15: "15 fps" },
  colors: { 256: "256 colours (best)", 128: "128 colours", 64: "64 colours" },
  dither: { sierra2_4a: "Sierra 2-4A (smoothest)", floyd_steinberg: "Floyd–Steinberg", bayer: "Bayer (crisp pattern)", none: "None (visible banding)" },
};

// a video goes by its title, an upload by its file's name
const gifKey = (s) => s.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "").slice(0, 50);      // (as gif_web._slug)
const gifLabel = (s, titles) => titles[s.name.replace(/\.\w+$/, "")] || stripEmoji(s.label);
// a GIF's file is called <video>-<date>-<time>.gif
function gifTitle(name, titles) {
  const base = name.replace(/(-\d{8}-\d{6})?\.gif$/, ""), key = Object.keys(titles).find((k) => gifKey(k) === base);
  return key ? titles[key] : base.replace(/-\d{8}-\d{6}$/, "").replace(/_/g, " ");
}

function drawGifGallery(made, titles) {
  const box = $("#gf-list");
  if (!box) return;
  box.innerHTML = made.length ? `<h3>Made so far</h3><div class="cards">${made.map((g) => `
    <div class="card"><img src="${esc(g.url)}?v=${Math.round(g.updated)}" loading="lazy" alt="" style="width:100%;border-radius:8px;background:#000">
      <div class="title small">${esc(gifTitle(g.name, titles))}</div>
      <div class="muted small">${ago(g.updated)} · ${(g.size / 1048576).toFixed(1)} MB</div>
      <div class="btns"><a class="btn" href="${esc(g.url)}" download="${esc(g.name)}">⬇ Download</a></div></div>`).join("")}</div>` : "";
}

async function pageGif() {
  const [d, vids] = await Promise.all([api("GET", "/api/gif"), api("GET", "/api/videos").catch(() => [])]);
  if (!pageOpen("gif")) return;
  const sources = new Map(d.sources.map((s) => [s.id, s])), titles = Object.fromEntries(vids.filter((v) => v.title).map((v) => [v.key, v.title]));
  app.innerHTML = `
    <h2>GIF</h2>
    <div class="panel gf">
      <div id="gf-prev"></div>
      <div class="gf-main"><label>Video<select id="gf-src">${d.sources.map((s) => `<option value="${esc(s.id)}">${esc(gifLabel(s, titles))}</option>`).join("") || '<option value="">No videos yet</option>'}</select></label>
        <div class="btns"><button id="gf-up" type="button">⬆ Upload a clip</button>${sources.size ? "" : '<a class="btn" href="#create">🎬 Make a video</a>'}
          <input type="file" id="gf-file" accept="video/mp4,video/quicktime,video/webm,.mp4,.mov,.m4v,.webm" hidden></div>
        <details class="cw-more"><summary>More <span class="muted small">- size, frame rate, colours</span></summary>
          <div class="row"><label>Size<select id="gf-w">${options(["0", "720", "540", "360"], "0", GIF_LABELS.width)}</select></label>
            <label>Frame rate<select id="gf-fps">${options(["0", "30", "24", "15"], "0", GIF_LABELS.fps)}</select></label>
            <label>Colours<select id="gf-col">${options(["256", "128", "64"], "256", GIF_LABELS.colors)}</select></label>
            <label>Dithering<select id="gf-dit">${options(["sierra2_4a", "floyd_steinberg", "bayer", "none"], "sierra2_4a", GIF_LABELS.dither)}</select></label></div>
          <p class="muted small">It starts with the best. If that is over 10 MB, the frame rate, then the size, then the colours are lowered until it fits.</p></details>
        <div class="btns"><button class="primary" id="gf-go">🎞 Make GIF</button><span class="muted small">Always under 10 MB</span></div>
        <div class="inline-job" id="gf-job"></div></div>
    </div>
    <div id="gf-list"></div>`;

  const src = $("#gf-src"), prev = $("#gf-prev");
  const show = () => {
    const s = sources.get(src.value);
    prev.innerHTML = s && s.url ? `<video src="${esc(s.url)}#t=0.5" controls preload="metadata" playsinline></video>` : "";
    $("#gf-go").disabled = !src.value;
  };
  src.onchange = show;
  show();
  drawGifGallery(d.gifs, titles);

  const file = $("#gf-file"), up = $("#gf-up");
  up.onclick = () => file.click();
  file.onchange = guard(async () => {
    const f = file.files[0];
    file.value = "";
    if (!f) return;
    const film = URL.createObjectURL(f);
    let r;
    await busy(up, "Uploading…", async () => {
      r = await api("POST", "/api/gif/upload", undefined, { body: f, headers: { "X-Filename": encodeURIComponent(f.name) } });
      if (!sources.size) src.innerHTML = "";
      sources.set(r.id, { id: r.id, url: film });
      src.insertAdjacentHTML("afterbegin", `<option value="${esc(r.id)}">${esc(f.name.replace(/\.\w+$/, ""))}</option>`);      // (what you chose under More stays)
      src.value = r.id;
      show();
    });
    if (src.isConnected) return toast("Uploaded and picked");
    URL.revokeObjectURL(film);
    if (!pageOpen("gif")) return toast("Your clip is uploaded. It's on the GIF page");
    await pageGif();                                        // you left and came back: the page of now gets it
    $("#gf-src").value = r.id; $("#gf-src").onchange();
    toast("Uploaded and picked");
  });

  $("#gf-go").onclick = guard(async () => {
    const job = await api("POST", "/api/gif/convert", {
      source: src.value, width: +$("#gf-w").value, fps: +$("#gf-fps").value,
      colors: +$("#gf-col").value, dither: $("#gf-dit").value,
    });
    watchJob(job, $("#gf-job"), async (j) => {
      if (j.status !== "done") return jobFailed(j, "The GIF couldn't be made");
      if (!$("#gf-job")) return toast("GIF ready ✓");         // the page was left
      const url = j.result.gif;
      $("#gf-job").innerHTML = `<div class="gf-done"><img src="${esc(url)}?v=${Date.now()}" alt="">
        <div><p><b>${esc(gifTitle(j.result.name, titles))}</b></p><a class="btn primary" href="${esc(url)}" download="${esc(j.result.name)}">⬇ Download GIF</a></div></div>`;
      toast("GIF ready ✓");
      const fresh = await api("GET", "/api/gif");
      drawGifGallery(fresh.gifs, titles);
    });
  });
}
