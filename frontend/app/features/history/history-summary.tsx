import { InfoTip } from "@/shared/ui/info-tip";

import type { AirQualityHistory, Pm25Sample } from "@/features/history/api";

const timeFormat = new Intl.DateTimeFormat(undefined, {
  weekday: "short",
  day: "numeric",
  month: "short",
  hour: "2-digit",
  minute: "2-digit",
});

type Figure = { label: string; value: string; detail: string; help: string };

/** Average, extremes, latest reading and coverage of the shown range. */
export function HistorySummary({ history }: { history: AirQualityHistory }) {
  const { samples } = history;
  const rangeSeconds = (new Date(history.end).getTime() - new Date(history.start).getTime()) / 1000;
  const expected = Math.round(rangeSeconds / history.intervalSeconds);
  const latest = samples[samples.length - 1];
  const lowest = extreme(samples, (a, b) => a.pm25 < b.pm25);
  const highest = extreme(samples, (a, b) => a.pm25 > b.pm25);
  const average =
    samples.length === 0
      ? null
      : samples.reduce((sum, sample) => sum + sample.pm25, 0) / samples.length;

  const figures: Figure[] = [
    {
      label: "Average",
      value: average == null ? "–" : `${average.toFixed(1)} µg/m³`,
      detail: `of ${samples.length} readings`,
      help: "Mean of the readings in this range. Missing readings are left out, not counted as zero.",
    },
    {
      label: "Highest",
      value: highest == null ? "–" : `${highest.pm25} µg/m³`,
      detail: highest == null ? "" : timeFormat.format(new Date(highest.at)),
      help: "The highest reading in this range, and when it was taken. The earliest one if several tie.",
    },
    {
      label: "Lowest",
      value: lowest == null ? "–" : `${lowest.pm25} µg/m³`,
      detail: lowest == null ? "" : timeFormat.format(new Date(lowest.at)),
      help: "The lowest reading in this range, and when it was taken. The earliest one if several tie.",
    },
    {
      label: "Readings",
      value: `${samples.length} of ${expected}`,
      detail: `${expected - samples.length} missing`,
      help: `VeSync stores one reading every ${history.intervalSeconds / 60} minutes. A reading is missing when VeSync has none for that time, for example while the purifier was offline or before it was set up. Breaks in the line show where.`,
    },
    {
      label: "Latest reading",
      value: latest == null ? "–" : `${latest.pm25} µg/m³`,
      detail: latest == null ? "" : timeFormat.format(new Date(latest.at)),
      help: "History ends at the last full hour, because VeSync rejects ranges that end within an hour. The purifier page shows the live reading.",
    },
  ];

  return (
    <dl className="grid grid-cols-2 gap-3 sm:grid-cols-5">
      {figures.map((figure) => (
        <div
          key={figure.label}
          className="card bg-base-100 p-3 card-border last:col-span-2 sm:last:col-span-1"
        >
          <dt className="flex items-center gap-1.5 text-xs text-base-content/70">
            {figure.label}
            <InfoTip label={figure.label}>{figure.help}</InfoTip>
          </dt>
          <dd className="text-lg font-semibold tabular-nums">{figure.value}</dd>
          <dd className="text-xs text-base-content/60">{figure.detail}</dd>
        </div>
      ))}
    </dl>
  );
}

function extreme(samples: Pm25Sample[], better: (a: Pm25Sample, b: Pm25Sample) => boolean) {
  let found: Pm25Sample | null = null;
  for (const sample of samples) {
    if (found == null || better(sample, found)) found = sample;
  }
  return found;
}
