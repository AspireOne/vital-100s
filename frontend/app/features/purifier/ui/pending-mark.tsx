import { BsHourglassSplit } from "react-icons/bs";

import { pendingSince, type DeviceState, type Setting } from "@/features/purifier/api/device-state";
import { Tooltip } from "@/shared/ui/tooltip";

const timeFormat = new Intl.DateTimeFormat(undefined, { timeStyle: "medium" });

/**
 * Marks a setting that VeSync accepted but does not report yet. The page shows the accepted
 * value meanwhile; status can lag a few minutes behind.
 */
export function PendingMark({ state, setting }: { state: DeviceState; setting: Setting }) {
  const acceptedAt = pendingSince(state, setting);
  if (acceptedAt == null) return null;

  return (
    <Tooltip
      content={`VeSync accepted this change at ${timeFormat.format(new Date(acceptedAt))}, but its status still reports the previous value. Status can take a few minutes to catch up; the page shows the accepted value meanwhile.`}
    >
      <button
        type="button"
        className="text-base-content/60"
        aria-label="Waiting for the purifier to report this change"
      >
        <BsHourglassSplit className="size-3.5" />
      </button>
    </Tooltip>
  );
}
