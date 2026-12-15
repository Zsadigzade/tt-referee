import { expect, test } from 'vitest'
import { rallyAt, scoreAt, seconds, type Match } from './timing'

const match: Match = { fps: 10, rallies: [1, 2].map(n => ({
  start: 20*n, end: 20*n + 9, predicted: 'left', server: 'left',
  score: { left: n, right: 0, games_left: 0, games_right: 0 }
})) }

test('frames are zero based', () => {
  expect(seconds(0, 120)).toBe(0)
  expect(seconds(90, 120)).toBe(0.75)
})
test('rally includes the full final frame and excludes gaps', () => {
  expect([1, 2, 2.99, 3, 4, 5].map(t => rallyAt(match, t))).toEqual([-1, 0, 0, -1, 1, -1])
})
test('score persists through the gap and the next rally', () => {
  expect([0, 2.99, 3, 3.5, 4, 5, 6].map(t => scoreAt(match, t).left))
    .toEqual([0, 0, 1, 1, 1, 2, 2])
})
