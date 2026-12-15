// Port of tt_referee/score.py, one point at a time: game to 11, win by 2, serve changes every
// 2 points (every point from 10-10). Sides are image sides; no end switching.
import { other, type Side } from "./judge";

export interface Score { left: number; right: number; server: Side; gamesLeft: number; gamesRight: number;
                         gameFirst: Side }

export const newScore = (firstServer: Side): Score =>
  ({ left: 0, right: 0, server: firstServer, gamesLeft: 0, gamesRight: 0, gameFirst: firstServer });

export function addPoint(s: Score, w: Side): Score {
  const n = { ...s, [w]: s[w] + 1 };
  if (n[w] >= 11 && n[w] - n[other(w)] >= 2) {
    n.left = n.right = 0;
    if (w === "left") n.gamesLeft++; else n.gamesRight++;
    n.gameFirst = other(n.gameFirst);
  }
  const played = n.left + n.right;
  const turns = played < 20 ? Math.floor(played / 2) : played - 10;
  n.server = turns % 2 === 0 ? n.gameFirst : other(n.gameFirst);
  return n;
}

const WORDS = ["love", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
  "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen", "seventeen", "eighteen", "nineteen", "twenty"];
const say = (n: number) => WORDS[n] ?? String(n);

/** Umpire call: the server's points first, e.g. "four - three, right serves". */
export function call(s: Score, gameWonBy?: Side): string {
  const [a, b] = s.server === "left" ? [s.left, s.right] : [s.right, s.left];
  const game = gameWonBy ? `Game ${gameWonBy}. Games ${say(s.gamesLeft)} - ${say(s.gamesRight)}. ` : "";
  return `${game}${say(a)} - ${say(b)}, ${s.server} serves`;
}
