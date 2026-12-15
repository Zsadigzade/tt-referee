export type Side = 'left' | 'right'
export interface Score {
  left: number
  right: number
  games_left: number
  games_right: number
}
export interface Rally {
  start: number
  end: number
  server: Side | null
  predicted: Side | null
  truth?: Side
  correct?: boolean
  score: Score
}
export interface Match {
  fps: number
  rallies: Rally[]
  message?: string
}

export function seconds(frame: number, fps: number) {
  return frame / fps
}

// End frames are inclusive. Award the point when that frame finishes.
export function scoreAt(match: Match, time: number): Score {
  return match.rallies.findLast(r => seconds(r.end + 1, match.fps) <= time)?.score
    ?? { left: 0, right: 0, games_left: 0, games_right: 0 }
}

export function rallyAt(match: Match, time: number) {
  return match.rallies.findIndex(r =>
    seconds(r.start, match.fps) <= time && time < seconds(r.end + 1, match.fps))
}
