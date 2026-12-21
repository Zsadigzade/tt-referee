import { existsSync, readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { fromTrack, inferHits, pyRound, rallyEvents, verdict, type Event, type Track } from "./judge";

const ev = (frame: number, kind: Event["kind"], side: Event["side"]): Event => ({ frame, kind, side });

/** Ball path through (frame, x, y) knots, linear in between, one point per frame. */
function path(knots: [number, number, number][]): Track {
  const t: Track = new Map();
  for (let k = 0; k + 1 < knots.length; k++) {
    const [f0, x0, y0] = knots[k], [f1, x1, y1] = knots[k + 1];
    for (let f = f0; f <= f1; f++) {
      const u = (f - f0) / (f1 - f0);
      t.set(f, [x0 + u * (x1 - x0), y0 + u * (y1 - y0), 1]);
    }
  }
  return t;
}

describe("fromTrack (synthetic)", () => {
  it("finds a bounce and a hit and labels sides by the net", () => {
    // left to right with a bounce at frame 40 (lowest point), turn at frame 80 (hit on the right)
    const t = path([[0, 200, 400], [40, 600, 700], [80, 1400, 450], [120, 900, 300]]);
    // 81, not 80: after smoothing the peak is a 2-frame plateau and the rule takes its second frame (Python agrees)
    expect(fromTrack(t, 960)).toEqual([ev(40, "bounce", "left"), ev(81, "hit", "right")]);
  });

  it("ignores jitter below MIN_MOVE and splits at gaps longer than 5 frames", () => {
    const still = new Map([...Array(50).keys()].map((f) => [f, [500 + (f % 2), 500, 1]] as const)) as Track;
    expect(fromTrack(still, 960)).toEqual([]);
    const t = path([[0, 200, 400], [40, 600, 700], [80, 1000, 400]]);
    for (let f = 36; f <= 44; f++) t.delete(f); // the bounce falls in a 9-frame hole
    expect(fromTrack(t, 960)).toEqual([]);
  });

  it("scales smoothing with fps like Python round()", () => {
    expect([0.5, 1.5, 2.5, 2.6].map(pyRound)).toEqual([0, 2, 2, 3]);
    const t = path([[0, 200, 400], [10, 600, 700], [20, 1000, 400]]); // the same rally at 30 fps
    expect(fromTrack(t, 960, 30)).toEqual([ev(10, "bounce", "left")]);
  });

  it("phone frame rate still sees turns", () => {
    // a serve at 30 fps with flat bounces: left, right 13 frames later, then the return stroke
    const t = path([[0, 300, 500], [4, 500, 516], [10, 900, 492], [17, 1300, 520], [24, 1600, 496], [34, 1000, 456]]);
    expect(fromTrack(t, 960, 30)).toEqual([ev(4, "bounce", "left"), ev(17, "bounce", "right"), ev(24, "hit", "right")]);
  });
});

describe("judge (synthetic)", () => {
  it("serve: own side, then far side, then no return -> server wins", () => {
    expect(verdict([ev(0, "serve", "left"), ev(20, "bounce", "left"), ev(40, "bounce", "right")])[0]).toBe("left");
  });
  // ITTF Statutes 2026: Law 2.9.1.1 (a serve touching the net, otherwise correct, is a let), 2.5.4 (a let is not
  // scored), 2.10.1.1 (otherwise the receiver scores when the serve is not correct). Same cases as tests/test_judge.py.
  const touch: Event = { frame: 25, kind: "net", side: null, detail: "touch" };
  it("a let serve scores no point, even when the receiver plays it", () => {
    const serve = [ev(10, "serve", "right"), ev(20, "bounce", "right"), touch, ev(30, "bounce", "left")];
    expect(verdict(serve)[0]).toBeNull();
    expect(verdict([...serve, ev(40, "hit", "left"), ev(50, "bounce", "left")])[0]).toBeNull();
  });
  it("a let serve that touches the net twice scores no point", () => {
    expect(verdict([ev(10, "serve", "right"), ev(20, "bounce", "right"), { ...touch, frame: 23 },
                    { ...touch, frame: 27 }, ev(30, "bounce", "left")])[0]).toBeNull();
  });
  it("a serve that touches the net and falls short is a fault", () => {
    expect(verdict([ev(10, "serve", "right"), ev(20, "bounce", "right"), touch])[0]).toBe("left");
  });
  it("a net touch after the serve keeps the rally live", () => {
    expect(verdict([ev(10, "serve", "right"), ev(20, "bounce", "right"), ev(30, "bounce", "left"),
                    ev(40, "hit", "left"), { ...touch, frame: 45 }, ev(50, "bounce", "right")])[0]).toBe("left");
  });
  it("serve straight to the far side is a fault", () => {
    expect(verdict([ev(0, "serve", "left"), ev(40, "bounce", "right")])[0]).toBe("right");
  });
  it("last hitter whose ball never lands loses", () => {
    expect(verdict([ev(0, "serve", "left"), ev(20, "bounce", "left"), ev(40, "bounce", "right"),
                    ev(60, "hit", "right")])[0]).toBe("left");
  });
  it("unknown side of the first bounce after the last hit is unjudgeable", () => {
    expect(verdict([ev(0, "hit", "left"), ev(20, "bounce", null)])[0]).toBeNull();
    expect(verdict([ev(20, "bounce", "left")])[0]).toBeNull();
  });
  it("infers a missing stroke between bounces on opposite sides, but not after the serve's own bounce", () => {
    const out = inferHits([ev(0, "serve", "left"), ev(20, "bounce", "left"), ev(40, "bounce", "right"),
                           ev(81, "bounce", "left")]);
    expect(out.filter((e) => e.detail === "inferred")).toEqual(
      [{ frame: 60, kind: "hit", side: "right", detail: "inferred" }]);
  });
  it("rallyEvents adds the serve and drops events at or before the start", () => {
    const t = path([[0, 200, 400], [40, 600, 700], [80, 1400, 450], [120, 900, 300]]);
    expect(rallyEvents(t, 960, 40, 120, "left")).toEqual([ev(40, "serve", "left"), ev(81, "hit", "right")]);
  });
});

// Parity with Python: needs `python scripts/export_parity.py` output (gitignored, from the CC BY-NC-SA data).
const PARITY = new URL("../parity/", import.meta.url);
const names = [...[1, 2, 3, 4, 5, 6, 7].map((i) => `test_${i}`), ...[1, 2, 3, 4, 5].map((i) => `game_${i}`)]
  .filter((n) => existsSync(new URL(`${n}.json`, PARITY)));

describe.skipIf(!names.length)("parity with Python on saved detections", () => {
  it.each(names)("%s: identical events and winners", (name) => {
    const ref = JSON.parse(readFileSync(new URL(`${name}.json`, PARITY), "utf8"));
    const track: Track = new Map(Object.entries(ref.track as Record<string, [number, number, number]>)
      .map(([f, p]) => [Number(f), p]));
    const norm = (es: Event[]) => es.map((e) => ({ ...e, detail: e.detail ?? "" }));
    expect(norm(fromTrack(track, ref.net_x, ref.fps))).toEqual(ref.events);
    for (const r of ref.rallies) {
      const [winner, evidence] = verdict(rallyEvents(track, ref.net_x, r.start, r.end, r.server, ref.fps));
      expect({ start: r.start, winner, evidence: norm(evidence) }).toEqual({ start: r.start, winner: r.winner,
                                                                            evidence: r.evidence });
    }
  });
});
