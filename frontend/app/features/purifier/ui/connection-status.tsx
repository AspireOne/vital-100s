import { useQuery } from "@tanstack/react-query";
import { BsArrowClockwise } from "react-icons/bs";

import { refresh, useDeviceCommand } from "@/features/purifier/api/commands";
import {
  deviceStateQueryOptions,
  REOPEN_DELAY_SECONDS,
  type DeviceEvents,
  type StreamStatus,
} from "@/features/purifier/api/device-state";
import { formatAgo } from "@/shared/format";
import { useNow } from "@/shared/hooks/use-now";
import { Tooltip } from "@/shared/ui/tooltip";
import { cn } from "@/shared/utils";

/** The ago text only needs to move every few seconds. */
const AGO_TICK_MS = 5000;

const timeFormat = new Intl.DateTimeFormat(undefined, { timeStyle: "medium" });

const STREAM: Record<StreamStatus, { label: string; tone: string; explanation: string }> = {
  connecting: {
    label: "Connecting…",
    tone: "status-warning",
    explanation: "Opening the server's update stream.",
  },
  live: {
    label: "Live",
    tone: "status-success",
    explanation:
      "Updates arrive by themselves. While a page is open, the server reads the purifier's status from VeSync every minute.",
  },
  retrying: {
    label: "Reconnecting…",
    tone: "status-warning",
    explanation: "The connection to the server dropped. The browser is reopening it.",
  },
  refused: {
    label: "Disconnected",
    tone: "status-error",
    explanation: `The server refused the update stream, for example because the VeSync session ended. The page checks the session and tries again ${REOPEN_DELAY_SECONDS} seconds later.`,
  },
};

type ConnectionStatusProps = { deviceId: string; events: DeviceEvents };

/** Whether updates arrive, when VeSync last reported, and a manual refresh. */
export function ConnectionStatus({ deviceId, events }: ConnectionStatusProps) {
  const state = useQuery(deviceStateQueryOptions(deviceId));
  const readNow = useDeviceCommand(deviceId, "Refresh", refresh);
  const now = useNow(AGO_TICK_MS);
  const readAt = state.data?.readAt ?? null;
  const stream = STREAM[events.status];

  return (
    <div className="flex items-center gap-2 text-xs text-base-content/70">
      <Tooltip
        content={
          <span className="flex flex-col gap-1">
            <span>{stream.explanation}</span>
            <span>
              {stream.label.replace("…", "")} since {timeFormat.format(events.statusSince)}.
            </span>
            <span>
              Last update received:{" "}
              {events.lastEventAt == null ? "none yet" : timeFormat.format(events.lastEventAt)}.
            </span>
            <span>
              Status read from VeSync:{" "}
              {readAt == null ? "not yet" : timeFormat.format(new Date(readAt))}.
            </span>
          </span>
        }
      >
        <button type="button" className="flex items-center gap-1.5">
          <span className={cn("status", stream.tone)} />
          {stream.label}
          {readAt != null && <span>· read {formatAgo(readAt, now)}</span>}
        </button>
      </Tooltip>
      <Tooltip content="Read the purifier's status from VeSync now.">
        <button
          type="button"
          className="btn btn-square btn-ghost btn-sm"
          aria-label="Read status now"
          disabled={readNow.isPending}
          onClick={() => readNow.mutate()}
        >
          <BsArrowClockwise className={cn("size-4", readNow.isPending && "animate-spin")} />
        </button>
      </Tooltip>
    </div>
  );
}
