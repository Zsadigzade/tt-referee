import { existsSync, readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { addPoint, call, newScore } from "./score";
import type { Side } from "./judge";

describe("score", () => {
  it("rotates serve every 2 points and calls the server's score first", () => {
    let s = newScore("left");
    for (const w of ["left", "left", "right", "left", "right", "right", "left"] as const) s = addPoint(s, w);
    expect([s.left, s.right, s.server]).toEqual([4, 3, "right"]); // 7 played: turn 3 -> right
    expect(call(s)).toBe("three - four, right serves");
    expect(call(newScore("left"))).toBe("love - love, left serves");
  });

  it("deuce: one serve each from 10-10, game needs 2 clear, players change ends and the same side opens the next game", () => {
    let s = newScore("left");
    for (let i = 0; i < 10; i++) s = addPoint(addPoint(s, "left"), "right");
    expect([s.left, s.right, s.server]).toEqual([10, 10, "left"]);
    s = addPoint(s, "left");
    expect([s.left, s.server, s.gamesLeft]).toEqual([11, "right", 0]);
    s = addPoint(s, "left");
    expect([s.left, s.right, s.gamesLeft, s.server]).toEqual([0, 0, 0, "left"]);
    expect(s.gamesRight).toBe(1); // the winner now plays on the right
    for (let i = 0; i < 11; i++) s = addPoint(s, "right");
    expect([s.gamesLeft, s.gamesRight, s.server]).toEqual([2, 0, "left"]); // the same player, back on the left
  });

  // Needs `python scripts/export_parity.py` output (see judge.test.ts).
  const ref = new URL("../parity/score.json", import.meta.url);
  it.skipIf(!existsSync(ref))("parity with Python timeline() on random matches", () => {
    for (const m of JSON.parse(readFileSync(ref, "utf8"))) {
      let s = newScore(m.first);
      expect(m.winners.map((w: Side) => {
        s = addPoint(s, w);
        return { left: s.left, right: s.right, server: s.server, games_left: s.gamesLeft, games_right: s.gamesRight };
      })).toEqual(m.states);
    }
  });
});
