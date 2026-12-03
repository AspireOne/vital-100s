export const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((label, index) => ({
  label,
  mask: 2 ** (index + 1),
}));
export const SECONDS_PER_MINUTE = 60;
export const SECONDS_PER_HOUR = 60 * SECONDS_PER_MINUTE;

export function formatClock(seconds: number) {
  const hours = Math.floor(seconds / SECONDS_PER_HOUR);
  const minutes = Math.floor((seconds % SECONDS_PER_HOUR) / SECONDS_PER_MINUTE);
  const remaining = seconds % SECONDS_PER_MINUTE;
  const parts = remaining === 0 ? [hours, minutes] : [hours, minutes, remaining];
  return parts.map((value) => String(value).padStart(2, "0")).join(":");
}
