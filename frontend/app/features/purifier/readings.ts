/** Interpretations of values the purifier reports, shared by the cards that show them. */
import type { components } from "@generated/api/schema";

type Countdown = components["schemas"]["Countdown"];

/** VeSync reports and takes room sizes in square feet; the page also shows square metres. */
const SQFT_PER_SQM = 10.763_910_4;

export const sqftToSqm = (sqft: number) => sqft / SQFT_PER_SQM;
export const sqmToSqft = (sqm: number) => sqm * SQFT_PER_SQM;

/** Seconds left at `now`, counting down from when VeSync measured the countdown. */
export function remainingSeconds(countdown: Countdown, now: number) {
  const elapsed = (now - new Date(countdown.measuredAt).getTime()) / 1000;
  return Math.max(0, countdown.remainingSeconds - elapsed);
}
