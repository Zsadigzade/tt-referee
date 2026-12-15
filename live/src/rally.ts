// Live rally cutting: a rally starts at the first ball after an idle spell and ends when no ball
// has been seen for IDLE_S seconds. shortcut: naive idle rule (a ball bouncing on the floor or a
// player holding it keeps a "rally" alive); upgrade to table-aware cuts once table calibration exists.
import { rallyEvents, verdict, type Event, type Side, type Track } from "./judge";

export const IDLE_S = 1.5;

export interface Rally { start: number; end: number; server: Side; winner: Side | null; evidence: Event[] }

export class RallyCutter {
  private track: Track = new Map();
  private start = -1;
  private lastBall = -1;

  /** Feed one processed frame. Returns a finished rally when this frame closes one. */
  push(frame: number, ball: [number, number, number] | null, fps: number, netX: number, server: Side): Rally | null {
    if (ball) {
      if (this.start < 0) this.start = frame;
      this.lastBall = frame;
      this.track.set(frame, ball);
      return null;
    }
    if (this.start < 0 || frame - this.lastBall <= IDLE_S * fps) return null;
    const [start, end] = [this.start, this.lastBall];
    const [winner, evidence] = verdict(rallyEvents(this.track, netX, start, end, server, fps));
    this.track = new Map();
    this.start = this.lastBall = -1;
    return { start, end, server, winner, evidence };
  }
}
