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
          {firmware.data.components.length === 0 ? (
            <Versions current={firmware.data.current} latest={firmware.data.latest} />
          ) : (
            <ul className="divide-y divide-base-300">
              {firmware.data.components.map((component) => (
                <li key={component.pluginName} className="space-y-2 py-3 first:pt-0 last:pb-0">
                  <h3 className="text-sm font-semibold">
                    {component.isMainFw
                      ? "Main firmware"
                      : component.pluginName === "mcuFw"
                        ? "Controller firmware"
                        : component.pluginName}{" "}
                    <code className="text-xs font-normal text-base-content/60">
                      {component.pluginName}
                    </code>
                  </h3>
                  <Versions current={component.currentVersion} latest={component.latestVersion} />
                  {component.releaseNotes && (
                    <details className="text-sm">
                      <summary className="cursor-pointer text-base-content/70">
                        Release notes
                      </summary>
                      <p className="mt-1 break-words whitespace-pre-wrap">
                        {component.releaseNotes}
                      </p>
                    </details>
                  )}
                </li>
              ))}
            </ul>
          )}
          <p className="text-sm text-base-content/70">
            {updateStatus(firmware.data.components)} Checked at{" "}
            {timeFormat.format(firmware.dataUpdatedAt)}.
          </p>
        </>
      )}
    </Section>
  );
}

function Versions({ current, latest }: { current: string | null; latest: string | null }) {
  return (
    <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1">
      <dt className="text-base-content/70">Installed</dt>
      <dd className="font-mono">{current || "not reported"}</dd>
      <dt className="text-base-content/70">Latest offered</dt>
      <dd className="font-mono">{latest || "not reported"}</dd>
    </dl>
  );
}

function updateStatus(components: { currentVersion: string; latestVersion: string }[]) {
  if (
    components.some(
      ({ currentVersion, latestVersion }) =>
        currentVersion && latestVersion && currentVersion !== latestVersion,
    )
  ) {
    return "VeSync offers an update in the official app.";
  }
  if (
    components.length === 0 ||
    components.some(({ currentVersion, latestVersion }) => !currentVersion || !latestVersion)
  ) {
    return "VeSync returned incomplete version information.";
  }
  return "The purifier runs the latest versions VeSync offers.";
}
