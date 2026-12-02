const SECONDS_PER_MINUTE = 60;
const SECONDS_PER_HOUR = 3600;

/** `h:mm:ss`, for countdowns. */
export function formatDuration(totalSeconds: number) {
  const seconds = Math.max(0, Math.round(totalSeconds));
  const hours = Math.floor(seconds / SECONDS_PER_HOUR);
  const minutes = Math.floor((seconds % SECONDS_PER_HOUR) / SECONDS_PER_MINUTE);
  const rest = seconds % SECONDS_PER_MINUTE;
  return `${hours}:${String(minutes).padStart(2, "0")}:${String(rest).padStart(2, "0")}`;
}

const relativeTime = new Intl.RelativeTimeFormat(undefined, { numeric: "auto" });

/** "now", "40 seconds ago", "5 minutes ago", for times in the recent past. */
export function formatAgo(time: string | number, now: number) {
  const seconds = Math.round((now - new Date(time).getTime()) / 1000);
  if (seconds < 5) return relativeTime.format(0, "second");
  if (seconds < SECONDS_PER_MINUTE) return relativeTime.format(-seconds, "second");
  if (seconds < SECONDS_PER_HOUR) {
    return relativeTime.format(-Math.floor(seconds / SECONDS_PER_MINUTE), "minute");
  }
  return relativeTime.format(-Math.floor(seconds / SECONDS_PER_HOUR), "hour");
}
