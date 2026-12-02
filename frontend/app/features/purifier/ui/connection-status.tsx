import { useQuery } from "@tanstack/react-query";
import { BsArrowClockwise } from "react-icons/bs";

import { refresh, useDeviceCommand } from "@/features/purifier/api/commands";
import { deviceStateQueryOptions, type StreamStatus } from "@/features/purifier/api/device-state";
import { formatAgo } from "@/shared/format";
import { useNow } from "@/shared/hooks/use-now";
import { Tooltip } from "@/shared/ui/tooltip";
import { cn } from "@/shared/utils";

/** The ago text only needs to move every few seconds. */
const AGO_TICK_MS = 5000;

const STREAM_LABELS: Record<StreamStatus, string> = {
  connecting: "Connecting…",
  live: "Live",
  reconnecting: "Reconnecting…",
};

/** Whether updates arrive, when VeSync last reported, and a manual refresh. */
export function ConnectionStatus({ deviceId, stream }: { deviceId: string; stream: StreamStatus }) {
  const state = useQuery(deviceStateQueryOptions(deviceId));
  const readNow = useDeviceCommand(deviceId, "Refresh", refresh);
  const now = useNow(AGO_TICK_MS);
  const readAt = state.data?.readAt;

  return (
    <div className="flex items-center gap-2 text-xs text-base-content/70">
      <Tooltip
        content={
          stream === "live"
            ? "Updates arrive by themselves. While this page is open, the server reads the purifier's status every minute."
            : "Waiting for the server's update stream."
        }
      >
        <button type="button" className="flex items-center gap-1.5">
          <span className={cn("status", stream === "live" ? "status-success" : "status-warning")} />
          {STREAM_LABELS[stream]}
        </button>
      </Tooltip>
      {readAt != null && <span>· {formatAgo(readAt, now)}</span>}
      <button
        type="button"
        className="btn btn-square btn-ghost btn-sm"
        aria-label="Read status now"
        disabled={readNow.isPending}
        onClick={() => readNow.mutate()}
      >
        <BsArrowClockwise className={cn("size-4", readNow.isPending && "animate-spin")} />
      </button>
    </div>
  );
}
