// Port of tt_referee/score.py, one point at a time: game to 11, win by 2, serve changes every
// 2 points (every point from 10-10). Sides are image sides: players change ends after every game, so games
// swap sides and the same image side opens each game.
// shortcut: no change of ends at 5 points in a deciding game (match length unknown), as in Python; needs a best-of input.
import { other, type Side } from "./judge";

export interface Score { left: number; right: number; server: Side; gamesLeft: number; gamesRight: number;
                         firstServer: Side }

export const newScore = (firstServer: Side): Score =>
  ({ left: 0, right: 0, server: firstServer, gamesLeft: 0, gamesRight: 0, firstServer });

export function addPoint(s: Score, w: Side): Score {
  const n = { ...s, [w]: s[w] + 1 };
  if (n[w] >= 11 && n[w] - n[other(w)] >= 2) {
    n.left = n.right = 0;
    if (w === "left") n.gamesLeft++; else n.gamesRight++;
    [n.gamesLeft, n.gamesRight] = [n.gamesRight, n.gamesLeft];
  }
  const played = n.left + n.right;
  const turns = played < 20 ? Math.floor(played / 2) : played - 10;
  n.server = turns % 2 === 0 ? n.firstServer : other(n.firstServer);
  return n;
}

const WORDS = ["love", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
  "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty"];
const say = (n: number) => WORDS[n] ?? String(n);

/** Umpire call: the server's points first, e.g. "four - three, right serves". */
export function call(s: Score): string {
  const [a, b] = s.server === "left" ? [s.left, s.right] : [s.right, s.left];
  return `${say(a)} - ${say(b)}, ${s.server} serves`;
}
