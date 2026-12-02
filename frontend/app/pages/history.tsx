import { useQuery } from "@tanstack/react-query";
import { useSearchParams } from "react-router";

import { historyQueryOptions } from "@/features/history/api";
import { HistorySummary } from "@/features/history/history-summary";
import { Pm25Chart } from "@/features/history/pm25-chart";
import { ReadingsTable } from "@/features/history/readings-table";
import { useDevice } from "@/features/purifier/device-context";
import { ErrorDetails } from "@/shared/ui/error-details";
import { Section } from "@/shared/ui/section";
import { Segmented } from "@/shared/ui/segmented";

/** The backend serves up to four weeks. */
const RANGES = [
  { hours: 24, label: "24 h" },
  { hours: 72, label: "3 days" },
  { hours: 168, label: "7 days" },
  { hours: 672, label: "4 weeks" },
] as const;
const DEFAULT_HOURS = 24;

const rangeFormat = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });

export default function HistoryPage() {
  const device = useDevice();
  const [params, setParams] = useSearchParams();
  // Unknown values fall back to the default instead of asking the backend for them.
  const hours =
    RANGES.find((range) => String(range.hours) === params.get("hours"))?.hours ?? DEFAULT_HOURS;
  const history = useQuery(historyQueryOptions(device.id, hours));

  return (
    <div className="flex flex-col gap-4">
      <Segmented
        label="Range"
        value={hours}
        sending={history.isPlaceholderData ? hours : null}
        options={RANGES.map((range) => ({ value: range.hours, label: range.label }))}
        onChange={(value) => setParams({ hours: String(value) }, { replace: true })}
      />
      {history.isPending ? (
        <span className="loading mx-auto mt-16 block loading-md loading-spinner" />
      ) : history.isError ? (
        <ErrorDetails error={history.error} onRetry={() => void history.refetch()} />
      ) : (
        <>
          <HistorySummary history={history.data} />
          <Section
            title="PM2.5 (µg/m³)"
            aside={
              <span className="text-right text-xs text-base-content/60">
                {rangeFormat.format(new Date(history.data.start))} –{" "}
                {rangeFormat.format(new Date(history.data.end))}
              </span>
            }
          >
            {history.data.samples.length === 0 ? (
              <p className="text-base-content/70">VeSync has no readings for this range.</p>
            ) : (
              <Pm25Chart history={history.data} />
            )}
          </Section>
          <ReadingsTable history={history.data} />
        </>
      )}
    </div>
  );
}
