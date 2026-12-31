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

function gifSourceOptions(list) {
  return list.length
    ? list.map((s) => `<option value="${esc(s.id)}">${esc(s.label)}</option>`).join("")
    : '<option value="">No videos yet - make one or upload a clip</option>';
}

function drawGifGallery(made) {
  const box = $("#gf-list");
  if (!box) return;
  box.innerHTML = made.length ? `<div class="cards">${made.map((g) => `
    <div class="card"><img src="${esc(g.url)}?v=${Math.round(g.updated)}" loading="lazy" alt="" style="width:100%;border-radius:8px;background:#000">
      <div class="title small">${esc(g.name)}</div>
      <div class="muted small">${ago(g.updated)} · ${(g.size / 1048576).toFixed(1)} MB</div>
      <div class="btns"><a class="btn" href="${esc(g.url)}" download="${esc(g.name)}">⬇ Download</a></div></div>`).join("")}</div>`
    : '<p class="muted">No GIFs yet.</p>';
}

async function pageGif() {
  const d = await api("GET", "/api/gif");
  if (!pageOpen("gif")) return;
  const sources = new Map(d.sources.map((s) => [s.id, s]));
  app.innerHTML = `
    <h2>Video → GIF</h2>
    <div class="panel">
      <p class="muted small" style="margin-top:0">Full quality: every frame at the video's own size and frame rate, one 256-colour palette
        worked out from the whole clip, and Sierra dithering so gradients stay smooth. Every GIF is kept under <b>10 MB</b>: if the best
        version would be bigger, the frame rate, then the size, then the colours are lowered just enough to fit.</p>
      <div class="row" style="align-items:end">
        <label style="flex:2">Video<select id="gf-src">${gifSourceOptions(d.sources)}</select></label>
        <div><button id="gf-up" type="button">⬆ Upload a clip</button>
          <input type="file" id="gf-file" accept="video/mp4,video/quicktime,video/webm,.mp4,.mov,.m4v,.webm" hidden></div>
      </div>
      <div class="row">
        <label>Size<select id="gf-w">${options(["0", "720", "540", "360"], "0", GIF_LABELS.width)}</select></label>
        <label>Frame rate<select id="gf-fps">${options(["0", "30", "24", "15"], "0", GIF_LABELS.fps)}</select></label>
        <label>Colours<select id="gf-col">${options(["256", "128", "64"], "256", GIF_LABELS.colors)}</select></label>
        <label style="flex:2">Dithering<select id="gf-dit">${options(["sierra2_4a", "floyd_steinberg", "bayer", "none"], "sierra2_4a", GIF_LABELS.dither)}</select></label>
      </div>
      <div id="gf-prev"></div>
      <div class="btns"><button class="primary" id="gf-go" ${sources.size ? "" : "disabled"}>🎞 Make GIF</button></div>
      <div class="inline-job" id="gf-job"></div>
    </div>
    <h3>Made so far</h3>
    <div id="gf-list"></div>`;

  const src = $("#gf-src"), prev = $("#gf-prev");
  const showPreview = () => {
    const s = sources.get(src.value);
    prev.innerHTML = s && s.url ? `<video src="${esc(s.url)}#t=0.5" controls preload="metadata" playsinline
      style="width:100%;max-width:260px;aspect-ratio:9/16;background:#000;border-radius:8px;margin-top:10px"></video>` : "";
  };
  src.onchange = showPreview;
  showPreview();
  drawGifGallery(d.gifs);

  $("#gf-up").onclick = () => $("#gf-file").click();
  $("#gf-file").onchange = guard(async () => {
    const f = $("#gf-file").files[0];
    if (!f) return;
    toast("Uploading clip…");
    const r = await api("POST", "/api/gif/upload", undefined, { body: f, headers: { "X-Filename": encodeURIComponent(f.name) } });
    toast("Clip uploaded");
    await pageGif();                       // rebuild the page so the new clip is in the list and selected
    $("#gf-src").value = r.id;
    $("#gf-src").dispatchEvent(new Event("change"));
  });

  $("#gf-go").onclick = guard(async () => {
    if (!src.value) throw new Error("pick a video first");
    const job = await api("POST", "/api/gif/convert", {
      source: src.value, width: +$("#gf-w").value, fps: +$("#gf-fps").value,
      colors: +$("#gf-col").value, dither: $("#gf-dit").value,
    });
    watchJob(job, $("#gf-job"), async (j) => {
      if (j.status !== "done") return jobFailed(j, "The GIF couldn't be made");
      if (!$("#gf-job")) return toast("GIF ready ✓");         // the page was left
      const url = j.result.gif;
      $("#gf-job").innerHTML = `<div class="panel" style="margin-top:10px"><h4 style="margin:0 0 8px">🎞 Done <span class="muted small">${esc(j.result.name)}</span></h4>
        <img src="${esc(url)}?v=${Date.now()}" alt="" style="width:100%;max-width:320px;border-radius:8px;background:#000">
        <div class="btns"><a class="btn primary" href="${esc(url)}" download="${esc(j.result.name)}">⬇ Download GIF</a></div></div>`;
      toast("GIF ready ✓");
      const fresh = await api("GET", "/api/gif");
      drawGifGallery(fresh.gifs);
    });
  });
}
