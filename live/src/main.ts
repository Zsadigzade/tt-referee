// The live page: frames -> detector (infer.ts) -> ball track -> match() (cut.ts) -> score on screen.
import { match, type Table } from "./cut";
import { FRAMES_IN, IN_H, IN_W, type Ball } from "./detect";
import { loadDetector, type Detector } from "./infer";
import type { Track } from "./judge";
import { call } from "./score";

const $ = <T extends HTMLElement>(sel: string) => document.querySelector<T>(sel)!;
const video = $<HTMLVideoElement>("video"), stage = $("#stage"), box = $("#box"), run = $<HTMLButtonElement>("#run");
const setup = $<HTMLFieldSetElement>("#setup"), modelIn = $<HTMLInputElement>("#model");
const fileIn = $<HTMLInputElement>("#file"), fpsIn = $<HTMLInputElement>("#fps"), tableIn = $<HTMLInputElement>("#table");
const status = (text: string) => { $("#status").textContent = text; };

const ctx = Object.assign(document.createElement("canvas"), { width: IN_W, height: IN_H })
  .getContext("2d", { willReadFrequently: true })!;
ctx.imageSmoothingQuality = "high"; // closest to Python's INTER_AREA, not identical

let detector: Detector | undefined, track: Track = new Map(), running = false, fps = 30, now = 0, drawn = 0;

function grab(): ImageData {
  ctx.drawImage(video, 0, 0, IN_W, IN_H);
  return ctx.getImageData(0, 0, IN_W, IN_H);
}

/** null when the field is empty or not a box. */
function table(): Table | null {
  const v = tableIn.value.split(",").map((s) => (s.trim() ? Number(s) : NaN));
  return v.length === 4 && v.every(Number.isFinite) && v[0] < v[2] && v[1] < v[3] ? v as Table : null;
}

// shortcut: judges the whole track again on every update; keep only the open rally if matches run for hours
function show(end = false): void {
  drawn = performance.now();
  const { rallies } = match(track, table(), video.videoWidth, fps, end ? Infinity : now);
  const last = rallies.at(-1), text = last ? call(last.score) : "";
  $("#points").textContent = last ? `${last.score.left} – ${last.score.right}` : "0 – 0";
  if ($("#call").textContent !== text) $("#call").textContent = text; // screen readers repeat every write
  $("#rallies").replaceChildren(...rallies.map((r) => {
    const s = Math.floor(r.start / fps), li = document.createElement("li");
    li.textContent = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")} ${r.server} served, ${r.winner ?? "nobody"} won`;
    return li;
  }));
}

async function detect(frames: { n: number; image: ImageData }[]): Promise<void> {
  const balls: Ball[] = await detector!.detect(frames.map((f) => f.image), video.videoHeight, video.videoWidth);
  balls.forEach((b, k) => { // rounded like Python's saved detections
    if (b) track.set(frames[k].n, [Number(b[0].toFixed(1)), Number(b[1].toFixed(1)), Number(b[2].toFixed(3))]);
  });
  now = frames[frames.length - 1].n;
  if (performance.now() - drawn > 500) show();
}

/** Every frame in order, as fast as the detector allows. */
async function runFile(): Promise<void> {
  const total = Math.round(video.duration * fps);
  if (!Number.isFinite(total)) throw new Error("the browser cannot tell how long this video is");
  video.pause();
  for (let f = 0; running && f < total; f += FRAMES_IN) {
    const frames = [];
    for (let n = f; n < Math.min(f + FRAMES_IN, total); n++) {
      const seeked = new Promise((ok) => video.addEventListener("seeked", ok, { once: true }));
      video.currentTime = (n + 0.5) / fps;
      await seeked;
      frames.push({ n, image: grab() });
    }
    await detect(frames);
    status(`${detector!.provider}: ${Math.round(100 * Math.min(1, (f + FRAMES_IN) / total))}% of the video`);
  }
}

/** Real time: when the detector falls behind, whole triplets are skipped. */
async function runCamera(): Promise<void> {
  let frames: { n: number; image: ImageData }[] = [], waiting: typeof frames | null = null, wake = () => {};
  let t0 = -1, taken = 0, skipped = 0;
  const onFrame: VideoFrameRequestCallback = (_, { mediaTime }) => {
    if (t0 < 0) t0 = mediaTime;
    frames.push({ n: Math.round((mediaTime - t0) * fps), image: grab() });
    if (frames.length === FRAMES_IN) {
      if (waiting) skipped++;
      taken++;
      waiting = frames;
      frames = [];
      wake();
    }
    if (running) video.requestVideoFrameCallback(onFrame);
  };
  video.requestVideoFrameCallback(onFrame);
  while (running) {
    const next = waiting as typeof frames | null;
    waiting = null;
    if (next) {
      await detect(next);
      status(`${detector!.provider}: live, ${Math.round(100 * skipped / taken)}% of frames skipped`);
    } else await new Promise<void>((ok) => { wake = ok; setTimeout(ok, 500); });
  }
}

run.onclick = async () => {
  if (running) { running = false; return; }
  const model = modelIn.files?.[0];
  if (!model || !video.videoWidth) return status("Choose the model and a video or the camera first.");
  if (!fpsIn.reportValidity() || !fpsIn.value) return;
  if (tableIn.value.trim() && !table()) return status("The table box needs left, top, right, bottom, e.g. 420, 480, 1510, 720.");
  running = setup.disabled = true;
  run.textContent = "Stop";
  [track, now, fps] = [new Map(), 0, Number(fpsIn.value)];
  show();
  try {
    status("Loading the model…");
    detector ??= await loadDetector(await model.arrayBuffer());
    await (video.srcObject ? runCamera() : runFile());
    show(true);
    status(`Done: ${track.size} frames with a ball.${table() ? "" : " No table box, so floor bounces counted."}`);
  } catch (e) {
    status(`Stopped: ${e instanceof Error ? e.message : e}`);
  } finally {
    running = setup.disabled = false;
    run.textContent = "Start";
  }
};

modelIn.onchange = () => { detector = undefined; };

function stopCamera(): void {
  (video.srcObject as MediaStream | null)?.getTracks().forEach((t) => t.stop());
  video.srcObject = null;
}

fileIn.onchange = () => {
  const file = fileIn.files?.[0];
  if (!file) return;
  stopCamera();
  URL.revokeObjectURL(video.src);
  video.src = URL.createObjectURL(file);
  status("Drag a box around the table top, set the frame rate of the video, then press Start.");
};
video.onerror = () => status("The browser cannot play this video.");

$("#camera").onclick = async () => {
  try {
    const stream = await navigator.mediaDevices.getUserMedia(
      { video: { facingMode: "environment", width: { ideal: 1920 }, frameRate: { ideal: 60 } } });
    stopCamera();
    fileIn.value = "";
    video.srcObject = stream;
    await video.play();
    fpsIn.value = String(Math.round(stream.getVideoTracks()[0].getSettings().frameRate ?? 30));
    status("Drag a box around the table top, then press Start.");
  } catch (e) {
    status(`No camera: ${e instanceof Error ? e.message : e}`);
  }
};

function drawBox(): void {
  const t = table();
  box.hidden = !t || !video.videoWidth;
  if (!t || box.hidden) return;
  const [w, h] = [video.videoWidth, video.videoHeight].map((v) => 100 / v);
  Object.assign(box.style, { left: `${t[0] * w}%`, top: `${t[1] * h}%`,
                             width: `${(t[2] - t[0]) * w}%`, height: `${(t[3] - t[1]) * h}%` });
}
tableIn.oninput = video.onloadedmetadata = drawBox;

stage.onpointerdown = (down) => {
  if (!video.videoWidth) return;
  const r = video.getBoundingClientRect();
  const at = (e: PointerEvent) => [
    Math.round(Math.min(1, Math.max(0, (e.clientX - r.left) / r.width)) * video.videoWidth),
    Math.round(Math.min(1, Math.max(0, (e.clientY - r.top) / r.height)) * video.videoHeight)];
  const [x0, y0] = at(down);
  stage.setPointerCapture(down.pointerId);
  stage.onpointermove = (e) => {
    const [x, y] = at(e);
    tableIn.value = [Math.min(x0, x), Math.min(y0, y), Math.max(x0, x), Math.max(y0, y)].join(", ");
    drawBox();
  };
  stage.onpointerup = stage.onpointercancel = () => { stage.onpointermove = null; };
};
