// Port of tt_referee/events.py (from_track, rally_events) and tt_referee/judge.py (verdict).
// Keep the arithmetic in the same order as Python: the parity test compares results exactly.

export type Side = "left" | "right";
export type Kind = "serve" | "hit" | "bounce" | "net";
export interface Event { frame: number; kind: Kind; side: Side | null; detail?: string }
export type Track = Map<number, [number, number, number]>; // frame -> (x, y, score), video pixels

const MAX_GAP = 5; // maximum number of missing frames to interpolate
const SMOOTH_RADIUS = 1 / 60; // seconds on either side of the moving average
const LOOK = 1 / 30; // seconds over which to measure motion before and after a turn
const MIN_MOVE = 3; // pixels of sustained motion needed to reject jitter
const DEBOUNCE = 1 / 15; // seconds between changes of the same kind

/** Python's round(): halves go to the even neighbour. */
export function pyRound(v: number): number {
  const f = Math.floor(v);
  const d = v - f;
  return d > 0.5 || (d === 0.5 && f % 2 !== 0) ? f + 1 : f;
}

function* segments(track: Track): Generator<[number, [number, number][]]> {
  let points: [number, number][] = [];
  let start = 0;
  for (const frame of [...track.keys()].sort((a, b) => a - b)) {
    const [x, y] = track.get(frame)!;
    if (points.length) {
      const gap = frame - start - points.length;
      if (gap > MAX_GAP) {
        yield [start, points];
        points = [];
      } else if (gap) {
        const [a, b] = points[points.length - 1];
        for (let i = 1; i <= gap; i++) {
          const t = i / (gap + 1);
          points.push([a + t * (x - a), b + t * (y - b)]);
        }
      }
    }
    if (!points.length) start = frame;
    points.push([x, y]);
  }
  if (points.length) yield [start, points];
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

/** Hits (horizontal reversals) and bounces (lowest points) in each continuous segment. */
export function fromTrack(track: Track, netX: number, fps = 120): Event[] {
  const radius = Math.max(1, pyRound(fps * SMOOTH_RADIUS));
  const step = Math.max(1, pyRound(fps * LOOK));
  const events: Event[] = [];
  for (const [start, points] of segments(track)) {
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
        kind = "bounce";
      } else continue;
      const prev = last[kind];
      if (prev !== undefined && i - prev < fps * DEBOUNCE) continue;
      last[kind] = i;
      events.push({ frame: start + i, kind, side: x < netX ? "left" : "right" });
    }
  }
  return events;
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

function winner(events: Event[]): Side | null {
  const hits = events.flatMap((e, i) => (e.kind === "hit" || e.kind === "serve" ? [i] : []));
  if (!hits.length) return null;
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
