import type { Pm25Sample } from "@/features/history/api";

const HOUR_MS = 3_600_000;
const DAY_MS = 24 * HOUR_MS;
/** Candidate spacings of time-axis ticks, smallest first. */
const TIME_STEPS_MS = [
  HOUR_MS,
  3 * HOUR_MS,
  6 * HOUR_MS,
  12 * HOUR_MS,
  DAY_MS,
  2 * DAY_MS,
  3 * DAY_MS,
  7 * DAY_MS,
];
/** Candidate spacings of value-axis ticks, as multiples of a power of ten. */
const VALUE_STEP_FACTORS = [1, 2, 5, 10];

export type Point = { time: number; pm25: number };

/** Samples as timestamps, split wherever readings are missing, so lines do not bridge gaps. */
export function toRuns(samples: Pm25Sample[], intervalSeconds: number): Point[][] {
  const runs: Point[][] = [];
  let run: Point[] = [];
  let previous: number | null = null;
  for (const sample of samples) {
    const time = new Date(sample.at).getTime();
    // A later reading than the next expected one means at least one is missing.
    if (previous != null && time - previous > intervalSeconds * 1000) {
      runs.push(run);
      run = [];
    }
    run.push({ time, pm25: sample.pm25 });
    previous = time;
  }
  if (run.length > 0) runs.push(run);
  return runs;
}

/** Evenly spaced round values from 0 that cover `max`, about `count` of them. */
export function valueTicks(max: number, count: number) {
  const rough = Math.max(max, 1) / count;
  const power = 10 ** Math.floor(Math.log10(rough));
  const step = (VALUE_STEP_FACTORS.find((factor) => factor * power >= rough) ?? 10) * power;
  const top = Math.ceil(Math.max(max, 1) / step) * step;
  return Array.from({ length: Math.round(top / step) + 1 }, (_, index) => index * step);
}

/** Tick times on local hour or midnight boundaries, at most `maxCount` of them. */
export function timeTicks(start: number, end: number, maxCount: number) {
  const step =
    TIME_STEPS_MS.find((candidate) => (end - start) / candidate <= maxCount) ??
    TIME_STEPS_MS[TIME_STEPS_MS.length - 1] ??
    DAY_MS;
  const first = new Date(start);
  if (step < DAY_MS) {
    first.setMinutes(0, 0, 0);
    const stepHours = step / HOUR_MS;
    first.setHours(Math.ceil(first.getHours() / stepHours) * stepHours);
  } else {
    first.setHours(24, 0, 0, 0);
  }
  const daily = step >= DAY_MS;
  const ticks: number[] = [];
  // Daily ticks advance by calendar days, which are 23 or 25 hours long when DST changes.
  for (const tick = first; tick.getTime() <= end;) {
    if (tick.getTime() >= start) ticks.push(tick.getTime());
    if (daily) tick.setDate(tick.getDate() + step / DAY_MS);
    else tick.setTime(tick.getTime() + step);
  }
  return { ticks, daily };
}

/** The point closest in time to `time`. `points` must be sorted by time. */
export function nearest(points: Point[], time: number): Point | null {
  let low = 0;
  let high = points.length - 1;
  while (low < high) {
    const middle = Math.floor((low + high) / 2);
    if ((points[middle]?.time ?? 0) < time) low = middle + 1;
    else high = middle;
  }
  const after = points[low];
  const before = points[low - 1];
  if (after == null) return null;
  if (before == null) return after;
  return time - before.time <= after.time - time ? before : after;
}
