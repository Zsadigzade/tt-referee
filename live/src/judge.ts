// Port of tt_referee/events.py (from_track, rally_events) and tt_referee/judge.py (verdict).
// Keep the arithmetic in the same order as Python: the parity test compares results exactly.

export type Side = "left" | "right";
export type Kind = "serve" | "hit" | "bounce" | "net";
export interface Event { frame: number; kind: Kind; side: Side | null; detail?: string }
export type Track = Map<number, [number, number, number]>; // frame -> (x, y, score), video pixels

export const MAX_GAP = 5; // maximum number of missing frames to interpolate
const SMOOTH_RADIUS = 1 / 60; // seconds on either side of the moving average
const LOOK = 1 / 30; // seconds over which to measure motion before and after a turn
const MIN_MOVE = 3; // pixels of sustained motion needed to reject jitter
const DEBOUNCE = 1 / 15; // seconds between changes of the same kind
const MAX_SPEED = 12_000; // pixels per second; a faster jump is another object, not the ball
const NET_CORD = 20; // pixels from the net; a lowest point this close is the ball clipping the net

/** Python's round(): halves go to the even neighbour. */
export function pyRound(v: number): number {
  const f = Math.floor(v);
  const d = v - f;
  return d > 0.5 || (d === 0.5 && f % 2 !== 0) ? f + 1 : f;
}

type Path = [number, [number, number][]]; // first frame, one point per frame

/** Split detections into paths the ball could fly: at most `reach` pixels per frame, no long gaps. */
function segments(track: Track, reach: number): Path[] {
  const done: Path[] = [];
  let live: Path[] = [];
  for (const frame of [...track.keys()].sort((a, b) => a - b)) {
    const [x, y] = track.get(frame)!;
    const missing = ([start, points]: Path) => frame - start - points.length;
    done.push(...live.filter((p) => missing(p) > MAX_GAP));
    live = live.filter((p) => missing(p) <= MAX_GAP);
    let best: { distance: number; gap: number; points: [number, number][] } | null = null;
    for (const path of live) {
      const gap = missing(path), points = path[1], [a, b] = points[points.length - 1];
      const distance = Math.hypot(x - a, y - b);
      if (distance <= reach * (gap + 1)
          && (!best || distance < best.distance || (distance === best.distance && gap < best.gap))) {
        best = { distance, gap, points };
      }
    }
    if (!best) {
      live.push([frame, [[x, y]]]);
      continue;
    }
    const { gap, points } = best, [a, b] = points[points.length - 1];
    for (let i = 1; i <= gap; i++) {
      const t = i / (gap + 1);
      points.push([a + t * (x - a), b + t * (y - b)]);
    }
    points.push([x, y]);
  }
  return [...done, ...live].sort((p, q) => p[0] - q[0]);
}

/** Python 3.12+ sum() on floats (Neumaier). A plain loop rounds differently and moves near-tied turns by a frame. */
export function pySum(values: number[]): number {
  let s = 0, c = 0;
  for (const v of values) {
    const t = s + v;
    c += Math.abs(s) >= Math.abs(v) ? (s - t) + v : (v - t) + s;
    s = t;
  }
  return s + c;
}

function smooth(values: number[], radius: number): number[] {
  return values.map((_, i) => {
    const w = values.slice(Math.max(0, i - radius), i + radius + 1);
    return pySum(w) / w.length;
  });
}

/** Hits (horizontal reversals) and bounces (lowest points) in each path. */
export function fromTrack(track: Track, netX: number, fps = 120): Event[] {
  const radius = pyRound(fps * SMOOTH_RADIUS);
  const step = Math.max(2, pyRound(fps * LOOK)); // at 30 fps a 1-frame look sees too little motion
  const events: Event[] = [];
  for (const [start, points] of segments(track, MAX_SPEED / fps)) {
    const xs = smooth(points.map((p) => p[0]), radius);
    const ys = smooth(points.map((p) => p[1]), radius);
    const last: Partial<Record<Kind, number>> = {};
    for (let i = step; i < points.length - step; i++) {
      const x = xs[i], y = ys[i];
      const before = x - xs[i - step], after = xs[i + step] - x;
      if (Math.min(Math.abs(before), Math.abs(after)) < MIN_MOVE) continue;
      let kind: Kind;
      if (before * after < 0) {
        if (!((xs[i - 1] < x && x >= xs[i + 1]) || (xs[i - 1] > x && x <= xs[i + 1]))) continue;
        kind = "hit";
      } else if (ys[i - 1] < y && y >= ys[i + 1] && y - Math.max(ys[i - step], ys[i + step]) >= MIN_MOVE) {
        kind = Math.abs(x - netX) < NET_CORD ? "net" : "bounce"; // a low point at the net: it touched
      } else continue;
      const prev = last[kind];
      if (prev !== undefined && i - prev < fps * DEBOUNCE) continue;
      last[kind] = i;
      events.push({ frame: start + i, kind, side: x < netX ? "left" : "right", ...(kind === "net" && { detail: "touch" }) });
    }
  }
  return events.sort((a, b) => a.frame - b.frame);
}

export function rallyEvents(ball: Track, netX: number, start: number, end: number,
                            server: Side | null, fps = 120): Event[] {
  const track: Track = new Map();
  for (let f = start; f <= end; f++) if (ball.has(f)) track.set(f, ball.get(f)!);
  return [{ frame: start, kind: "serve", side: server },
          ...fromTrack(track, netX, fps).filter((e) => e.frame > start)];
}

export const other = (s: Side): Side => (s === "left" ? "right" : "left");

/** Add a hit by side A between bounces A then B with no hit between; a serve's own bounce is skipped. */
export function inferHits(events: Event[]): Event[] {
  const out: Event[] = [];
  let prev: Event | null = null, serveBounce = false;
  for (const e of events) {
    if (e.kind === "bounce" && prev?.kind === "bounce" && !serveBounce
        && e.side !== null && prev.side !== null && e.side !== prev.side) {
      out.push({ frame: Math.floor((prev.frame + e.frame) / 2), kind: "hit", side: prev.side, detail: "inferred" });
    }
    out.push(e);
    if (e.kind !== "net") {
      serveBounce = e.kind === "bounce" && prev?.kind === "serve" && e.side !== null && e.side === prev.side;
      prev = e;
    }
  }
  return out;
}

/** ITTF Statutes 2026, Law 2.9.1.1: a serve that touches the net, if otherwise correct, is a let (2.5.4: no point). */
function isLet(events: Event[]): boolean {
  const serve = events.findIndex((e) => e.kind === "serve");
  if (serve < 0) return false;
  const path: Event[] = [];
  for (const e of events.slice(serve + 1)) {
    if (e.kind === "hit") break;
    // touches in a row (the ball rolled on the net cord) count once
    if (e.kind === "bounce" || (e.kind === "net" && e.detail === "touch" && path.at(-1)?.kind !== "net")) path.push(e);
  }
  const side = events[serve].side;
  return path.slice(0, 3).map((e) => e.kind).join() === "bounce,net,bounce"
    && side !== null && path[0].side === side && path[2].side === other(side);
}

function winner(events: Event[]): Side | null {
  const hits = events.flatMap((e, i) => (e.kind === "hit" || e.kind === "serve" ? [i] : []));
  if (!hits.length || isLet(events)) return null;
  const lastI = hits[hits.length - 1], last = events[lastI];
  if (last.side === null) return null;
  const sides = events.slice(lastI + 1).filter((e) => e.kind === "bounce").map((e) => e.side);
  const want = last.kind === "serve" ? [last.side, other(last.side)] : [other(last.side)];
  for (let k = 0; k < Math.min(sides.length, want.length); k++) {
    if (sides[k] === null) return null;
    if (sides[k] !== want[k]) return other(last.side);
  }
  return sides.length >= want.length ? last.side : other(last.side); // too few bounces: never landed
}

/** Winner (null = unjudgeable) and the evidence including inferred strokes. */
export function verdict(events: Event[]): [Side | null, Event[]] {
  const evidence = inferHits([...events].sort((a, b) => a.frame - b.frame));
  return [winner(evidence), evidence];
}
