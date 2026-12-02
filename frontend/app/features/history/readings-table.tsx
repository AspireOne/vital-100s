import { useState } from "react";

import type { AirQualityHistory } from "@/features/history/api";

const timeFormat = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });

/** Every reading in the range, as VeSync returned them; rendered only when opened. */
export function ReadingsTable({ history }: { history: AirQualityHistory }) {
  const [open, setOpen] = useState(false);

  return (
    <details
      className="collapse-arrow collapse bg-base-100 card-border"
      onToggle={(event) => setOpen(event.currentTarget.open)}
    >
      <summary className="collapse-title font-semibold">
        All {history.samples.length} readings
      </summary>
      <div className="collapse-content">
        {open && (
          <div className="max-h-96 overflow-y-auto">
            <table className="table-pin-rows table table-sm">
              <thead>
                <tr>
                  <th>Time</th>
                  <th className="text-right">PM2.5 (µg/m³)</th>
                </tr>
              </thead>
              <tbody>
                {history.samples.map((sample) => (
                  <tr key={sample.at}>
                    <td title={sample.at}>{timeFormat.format(new Date(sample.at))}</td>
                    <td className="text-right tabular-nums">{sample.pm25}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </details>
  );
}
