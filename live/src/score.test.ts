import { describe, expect, it } from "vitest";
import { addPoint, call, newScore } from "./score";

describe("score", () => {
  it("rotates serve every 2 points and calls the server's score first", () => {
    let s = newScore("left");
    for (const w of ["left", "left", "right", "left", "right", "right", "left"] as const) s = addPoint(s, w);
    expect([s.left, s.right, s.server]).toEqual([4, 3, "right"]); // 7 played: turn 3 -> right
    expect(call(s)).toBe("three - four, right serves");
    expect(call(newScore("left"))).toBe("love - love, left serves");
  });

  it("deuce: one serve each from 10-10, game needs 2 clear, next game starts with the other server", () => {
    let s = newScore("left");
    for (let i = 0; i < 10; i++) s = addPoint(addPoint(s, "left"), "right");
    expect([s.left, s.right, s.server]).toEqual([10, 10, "left"]);
    s = addPoint(s, "left");
    expect([s.left, s.server, s.gamesLeft]).toEqual([11, "right", 0]);
    s = addPoint(s, "left");
    expect([s.left, s.right, s.gamesLeft, s.server]).toEqual([0, 0, 1, "right"]);
    expect(call(s, "left")).toBe("Game left. Games one - love. love - love, right serves");
  });
});
