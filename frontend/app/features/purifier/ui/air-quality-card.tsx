import { AIR_QUALITY_LEVELS, SPEEDS } from "@/features/purifier/copy";
import { Tooltip } from "@/shared/ui/tooltip";
import { cn } from "@/shared/utils";

import type { PurifierStatus } from "@/features/purifier/api/device-state";

const PM25_HELP =
  "Fine particles, measured live. WHO guidelines: 15 µg/m³ over 24 hours, 5 µg/m³ over a year.";
/** Filter life at or below this is shown as a warning. */
const FILTER_LOW_PERCENT = 10;

/** PM2.5, Levoit's air quality level, the actual fan speed and the filter life. */
export function AirQualityCard({ status }: { status: PurifierStatus }) {
  const level =
    status.airQualityLevel == null ? null : AIR_QUALITY_LEVELS[status.airQualityLevel - 1];
  const speed = SPEEDS.find((step) => step.value === status.fanSpeed);

  return (
    <section className="card bg-neutral text-neutral-content">
      <div className="card-body gap-4 p-5">
        <Tooltip content={PM25_HELP}>
          <button type="button" className="w-fit text-left text-sm text-neutral-content/70">
            Fine particles · PM2.5
          </button>
        </Tooltip>
        <div className="flex items-end justify-between gap-4">
          <p className="flex items-baseline gap-2">
            <span className="text-6xl font-semibold tabular-nums">{status.pm25 ?? "–"}</span>
            <span className="text-neutral-content/70">µg/m³</span>
          </p>
          {level != null && (
            <p className="flex items-center gap-2 text-lg font-semibold">
              <span className={cn("status status-lg", level.tone)} />
              {level.label}
            </p>
          )}
        </div>
        <dl className="grid grid-cols-2 gap-3 border-t border-neutral-content/15 pt-4 text-sm">
          <div>
            <dt className="text-neutral-content/70">Fan speed</dt>
            <dd className="font-medium">
              {!status.power
                ? "Standby"
                : speed != null
                  ? `${speed.name} · ${speed.value}/${SPEEDS.length}`
                  : // Automatic modes can report values outside the four steps, such as 0.
                    (status.fanSpeed ?? "–")}
            </dd>
          </div>
          <div>
            <dt className="text-neutral-content/70">Filter life</dt>
            <dd
              className={cn(
                "font-medium",
                status.filterLifePercent != null &&
                  status.filterLifePercent <= FILTER_LOW_PERCENT &&
                  "text-warning",
              )}
            >
              {status.filterLifePercent == null ? "–" : `${status.filterLifePercent}%`}
            </dd>
          </div>
        </dl>
      </div>
    </section>
  );
}
