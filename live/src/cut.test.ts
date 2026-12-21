import { existsSync, readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { match, onTable, rallies, type Table } from "./cut";
import { verdict, type Event, type Track } from "./judge";

// Same cases as tests/test_cut.py. "b" / "h" + "l" / "r" and a frame, e.g. ["bl", 100].
const ev = (...items: [string, number][]): Event[] => items.map(([k, frame]) =>
  ({ frame, kind: k[0] === "b" ? "bounce" : "hit", side: k[1] === "l" ? "left" : "right" }));
const cuts = (events: Event[], fps?: number) => rallies(events, fps).map((r) => r.events);
const winners = (events: Event[]) => cuts(events).map((r) => verdict(r)[0]);

describe("cut (synthetic)", () => {
  it("a serve into the net gives the receiver the point (ITTF Law 2.10.1.1)", () => {
    const events = ev(["hl", 85], ["bl", 100], ["hl", 400]);
    events.splice(2, 0, { frame: 118, kind: "net", side: "left", detail: "touch" });
    const found = cuts(events);
    expect(found.map((r) => r.map((e) => [e.kind, e.side]))).toEqual([[["serve", "left"], ["bounce", "left"], ["net", "left"]]]);
    expect(verdict(found[0])[0]).toBe("right");
    expect(cuts(events.filter((e) => e.frame !== 85))).toEqual([]); // no racket before the bounce: not a serve
    expect(cuts(events.filter((e) => e.frame !== 118))).toEqual([]); // the ball just stops: no clear evidence
  });
  it("a let serve is cut and scores no point", () => {
    const events = ev(["bl", 100], ["br", 145]);
    events.splice(1, 0, { frame: 120, kind: "net", side: "left", detail: "touch" });
    expect(winners(events)).toEqual([null]);
  });
  it("a serve starts a rally and silence ends it", () => {
    const [first, second] = cuts(ev(["bl", 100], ["br", 145], ["hr", 170], ["bl", 215],
                                    ["br", 900], ["bl", 945], ["hl", 965]));
    expect(first.map((e) => [e.kind, e.side])).toEqual([["serve", "left"], ["bounce", "left"], ["bounce", "right"],
                                                        ["hit", "right"], ["bounce", "left"]]);
    expect([first[0].frame, first[4].frame, verdict(first)[0]]).toEqual([86, 215, "right"]);
    expect([second[0].side, verdict(second)[0]]).toEqual(["right", "right"]);
  });

  it("touches after the point do not count", () => {
    const serve: [string, number][] = [["bl", 100], ["br", 145]];
    expect(winners(ev(...serve, ["hr", 170], ["bl", 215], ["hl", 240], ["hr", 290], ["bl", 330]))).toEqual(["right"]);
    expect(winners(ev(...serve, ["br", 195], ["hr", 210], ["bl", 250]))).toEqual(["left"]);
    expect(winners(ev(...serve, ["hr", 170], ["br", 200], ["hl", 260]))).toEqual(["left"]);
  });

  it("passing the ball back is not a serve", () => {
    expect(cuts(ev(["bl", 100], ["br", 156]))).toEqual([]);
    expect(cuts(ev(["bl", 100], ["br", 156], ["hr", 180]))).toHaveLength(1);
    expect(cuts(ev(["bl", 100], ["br", 170], ["hr", 190]))).toEqual([]);
  });

  it("times are in seconds", () => {
    const [half] = cuts(ev(["bl", 50], ["br", 72], ["hr", 85], ["bl", 108]), 60);
    expect(half.map((e) => e.frame)).toEqual([43, 50, 72, 85, 108]);
  });

  it("floor bounces are dropped", () => {
    const events = ev(["bl", 10], ["br", 60], ["hr", 80], ["bl", 100]);
    const track: Track = new Map([[10, [500, 500, 1]], [58, [1200, 500, 1]], [80, [1700, 900, 1]], [100, [300, 900, 1]]]);
    expect(onTable(events, track, [400, 400, 1500, 600]).map((e) => e.frame)).toEqual([10, 60, 80]);
    expect(onTable(events, track, [0, 0, 1920, 1080])).toEqual(events);
  });

  it("cuts and scores a video without labels (tests/test_match.py)", () => {
    const track: Track = new Map([...Array(91).keys()].map((f) =>
      [f, [400 + 12 * f, 500 - 4 * Math.min(Math.abs(f - 20), Math.abs(f - 65)), 1]]));
    const [rally, ...rest] = match(track, [300, 300, 1580, 700], 1920).rallies;
    expect([rally.start, rally.server, rally.winner, rally.score.left, rest]).toEqual([6, "left", "left", 1, []]);
    expect(match(track, [300, 300, 1000, 700], 1920).rallies).toEqual([]); // floor
    expect(match(track, [300, 300, 1580, 700], 1920, 120, 90).rallies).toEqual([]); // the return may still come
  });
});

// Parity with Python: needs `python scripts/export_parity.py` output (see judge.test.ts).
const PARITY = new URL("../parity/", import.meta.url);
const names = [...[1, 2, 3, 4, 5, 6, 7].map((i) => `test_${i}`), ...[1, 2, 3, 4, 5].map((i) => `game_${i}`)]
  .filter((n) => existsSync(new URL(`${n}.json`, PARITY)));

describe.skipIf(!names.length)("cut parity with Python on saved detections", () => {
  const load = (name: string) => JSON.parse(readFileSync(new URL(`${name}.json`, PARITY), "utf8"));
  const everyNth = (ref: { track: Record<string, [number, number, number]> }, n: number): Track =>
    new Map(Object.entries(ref.track).filter(([f]) => Number(f) % n === 0).map(([f, p]) => [Number(f) / n, p]));
  const source = (e: Event) => ({ frame: e.frame, kind: e.kind, side: e.side,
    source: e.detail === "inferred" ? "inferred" : e.kind === "serve" ? "label" : "track" });

  it.each(names)("%s: identical events, cuts, winners and scores at 120, 60 and 30 fps", (name) => {
    const ref = load(name);
    expect(ref.auto.map((a: { fps: number }) => a.fps)).toEqual([120, 60, 30]);
    for (const a of ref.auto) {
      const got = match(everyNth(ref, 120 / a.fps), ref.table as Table, 1920, a.fps);
      expect(got.events.map(source)).toEqual(a.events);
      expect(got.rallies.map(({ winner, evidence, score: s, ...r }) => ({ ...r, predicted: winner,
        events: evidence.map(source), score: { left: s.left, right: s.right, server: s.server,
                                               games_left: s.gamesLeft, games_right: s.gamesRight } })))
        .toEqual(a.rallies);
    }
  });

  it.each(names)("%s: a point shown while the video runs never changes later", (name) => {
    for (const fps of [120, 30]) {
      const ref = load(name), table = ref.table as Table;
      const track: Track = new Map([...everyNth(ref, 120 / fps)].filter(([f]) => f < 60 * fps)); // first minute
      const all = match(track, table, 1920, fps).rallies, end = Math.max(...track.keys());
      for (let now = 0; now < end; now += Math.round(fps / 3)) {
        const seen: Track = new Map([...track].filter(([f]) => f <= now));
        const shown = match(seen, table, 1920, fps, now).rallies;
        expect(shown).toEqual(all.slice(0, shown.length));
      }
    }
  });
});
