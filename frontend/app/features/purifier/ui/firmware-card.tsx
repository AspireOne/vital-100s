import { useQuery } from "@tanstack/react-query";
import { BsArrowClockwise } from "react-icons/bs";

import { firmwareQueryOptions } from "@/features/purifier/api/firmware";
import { ErrorDetails } from "@/shared/ui/error-details";
import { Section } from "@/shared/ui/section";
import { cn } from "@/shared/utils";

const timeFormat = new Intl.DateTimeFormat(undefined, { timeStyle: "medium" });

/** Installed firmware, and the latest version VeSync offers, as VeSync reports them. */
export function FirmwareCard({ deviceId }: { deviceId: string }) {
  const firmware = useQuery(firmwareQueryOptions(deviceId));

  return (
    <Section
      title="Firmware"
      aside={
        <button
          type="button"
          className="btn btn-ghost btn-xs"
          disabled={firmware.isFetching}
          onClick={() => void firmware.refetch()}
        >
          <BsArrowClockwise className={cn("size-3.5", firmware.isFetching && "animate-spin")} />
          Check again
        </button>
      }
    >
      {firmware.isPending ? (
        <span className="loading loading-sm loading-spinner" />
      ) : firmware.isError ? (
        <ErrorDetails error={firmware.error} />
      ) : (
        <>
          <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1">
            <dt className="text-base-content/70">Installed</dt>
            <dd className="font-mono">{firmware.data.current ?? "not reported"}</dd>
            <dt className="text-base-content/70">Latest offered</dt>
            <dd className="font-mono">{firmware.data.latest ?? "not reported"}</dd>
          </dl>
          <p className="text-sm text-base-content/70">
            {firmware.data.latest == null || firmware.data.current == null
              ? "VeSync did not report both versions, so whether an update exists is unknown."
              : firmware.data.latest === firmware.data.current
                ? "The purifier runs the latest version VeSync offers."
                : "VeSync offers a newer version. Install it from the VeSync app."}{" "}
            Checked at {timeFormat.format(firmware.dataUpdatedAt)}.
          </p>
        </>
      )}
    </Section>
  );
}
