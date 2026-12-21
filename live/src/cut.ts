// Port of tt_referee/cut.py (on_table, rallies) and the no-labels path of tt_referee/match.py (build).
// Keep the arithmetic in the same order as Python: the parity test compares results exactly.
import { fromTrack, MAX_GAP, other, pyRound, verdict, type Event, type Side, type Track } from "./judge";
import { addPoint, newScore, type Score } from "./score";

export type Table = [number, number, number, number]; // left, top, right, bottom in video pixels

const SERVE = [38 / 120, 60 / 120]; // seconds from own-side bounce to far-side bounce
const PASS = 52 / 120; // slower than this and nobody replies: a player passed the ball back between points
const REPLY = 60 / 120; // longest wait for that reply
const LEAD = 14 / 120; // racket contact before the serve's first bounce
const QUIET = 1.0; // no event for this long ends the rally
const EDGE = 20; // pixels; a bounce may be this far outside the table box
const FAULT_LEAD = 30 / 120; // a serve into the net: longest wait from the racket to the serve's own-side bounce
const SETTLE = 12; // frames after which fromTrack no longer changes an event (look + smoothing + longest gap)

/** Drop bounces outside the table box: the ball hit the floor. */
export function onTable(events: Event[], track: Track, [left, top, right, bottom]: Table): Event[] {
  const inside = (frame: number) => {
    let near: number | undefined; // ties keep the earlier frame, like Python's min()
    for (let f = frame - MAX_GAP; f <= frame + MAX_GAP; f++) {
      if (track.has(f) && (near === undefined || Math.abs(f - frame) < Math.abs(near - frame))) near = f;
    }
    const [x, y] = track.get(near!)!;
    return left - EDGE <= x && x <= right + EDGE && top - EDGE <= y && y <= bottom + EDGE;
  };
  return events.filter((e) => e.kind !== "bounce" || inside(e.frame));
}

function isServe(events: Event[], i: number, fps: number): boolean {
  const own = events[i], far = events[i + 1], reply: Event | undefined = events[i + 2];
  const gap = (far.frame - own.frame) / fps;
  if (own.kind !== "bounce" || far.kind !== "bounce" || own.side === far.side
      || !(SERVE[0] <= gap && gap <= SERVE[1])) return false;
  return gap <= PASS || (reply !== undefined && reply.kind === "hit" && reply.side === far.side
                         && reply.frame - far.frame <= REPLY * fps);
}

/** A serve into the net: racket, bounce on the same side, then a net touch before any far-side bounce. */
function fault(events: Event[], nets: Event[], i: number, fps: number): Event | undefined {
  if (i === 0) return undefined;
  const [hit, own, nxt] = events.slice(i - 1, i + 2);
  if (hit.kind !== "hit" || own.kind !== "bounce" || hit.side !== own.side
      || own.frame - hit.frame > FAULT_LEAD * fps) return undefined;
  const end = own.frame + SERVE[1] * fps;
  if (nxt.kind === "bounce" && nxt.side !== own.side && nxt.frame <= end) return undefined; // it reached the far side
  return nets.find((n) => own.frame < n.frame && n.frame < Math.min(nxt.frame, end));
}

/** `over`: an event decided the point. `last`: frame of the last event looked at, counted or not. */
export interface Cut { events: Event[]; over: boolean; last: number }

/** Each rally is its serve plus the events that count; it ends at the deciding event or after QUIET seconds. */
export function rallies(all: Event[], fps = 120): Cut[] {
  const nets = all.filter((e) => e.kind === "net"); // net touches do not steer the cut; they go to the judge
  const events = all.filter((e) => e.kind !== "net");
  const out: Cut[] = [];
  let i = 0;
  while (i < events.length - 1) {
    const own = events[i];
    if (!isServe(events, i, fps)) {
      const touch = fault(events, nets, i, fps); // ITTF Law 2.10.1.1: the receiver scores
      if (touch) out.push({ events: [{ frame: own.frame - pyRound(LEAD * fps), kind: "serve", side: own.side }, own, touch],
                            over: true, last: events[i + 1].frame });
      i++;
      continue;
    }
    const rally: Event[] = [{ frame: own.frame - pyRound(LEAD * fps), kind: "serve", side: own.side }, own, events[i + 1]];
    let hitter = own.side as Side, landed = true, over = false;
    i += 2;
    while (i < events.length && !over && events[i].frame - events[i - 1].frame <= QUIET * fps) {
      const e = events[i++], mine = e.side === hitter;
      if (e.kind === "hit") {
        if (mine) continue; // the same stroke again, or the hitter moving
        over = !landed; // it reached the opponent without a bounce: out
        if (over) continue;
        hitter = e.side as Side;
        landed = false;
      } else if (mine && landed) hitter = other(hitter); // the return stroke was not seen
      else if (mine || landed) over = true; // own side (net), or a second bounce on the opponent's side
      else landed = true;
      rally.push(e);
    }
    const touches = nets.filter((n) => rally[1].frame < n.frame && n.frame < rally[rally.length - 1].frame);
    out.push({ events: [...rally, ...touches].sort((a, b) => a.frame - b.frame), over, last: events[i - 1].frame });
  }
  return out;
}

export interface Rally { start: number; end: number; server: Side; winner: Side | null; evidence: Event[]; score: Score }

/**
 * Cut, judge and score a video. Without a table box the net is assumed mid-picture and floor bounces count.
 * While the video still runs, `now` is the last processed frame: rallies that can still change are left out.
 */
export function match(track: Track, table: Table | null, width: number, fps = 120, now = Infinity):
    { events: Event[]; rallies: Rally[] } {
  let events = fromTrack(track, table ? (table[0] + table[2]) / 2 : width / 2, fps);
  if (table) events = onTable(events, track, table);
  let score: Score | undefined;
  const done = rallies(events, fps).filter((c) => now - c.last > SETTLE + (c.over ? 0 : QUIET * fps));
  return { events, rallies: done.map(({ events: seen }) => {
    const server = seen[0].side as Side;
    const [winner, evidence] = verdict(seen);
    score ??= newScore(server);
    if (winner) score = addPoint(score, winner);
    return { start: Math.max(0, seen[0].frame), end: seen[seen.length - 1].frame, server, winner, evidence, score };
  }) };
}
