import { useQuery } from "@tanstack/react-query";

import { firmwareQueryOptions } from "@/features/purifier/api/firmware";
import { Section } from "@/shared/ui/section";

/** Installed firmware, and whether VeSync offers a newer one. */
export function FirmwareCard({ deviceId }: { deviceId: string }) {
  const firmware = useQuery(firmwareQueryOptions(deviceId));

  return (
    <Section title="Firmware">
      {firmware.isPending ? (
        <span className="loading loading-sm loading-spinner" />
      ) : firmware.isError ? (
        <p className="text-sm text-error">{firmware.error.message}</p>
      ) : (
        <>
          <p>
            Version <span className="font-medium">{firmware.data.current ?? "unknown"}</span>
          </p>
          <p className="text-sm text-base-content/70">
            {firmware.data.latest == null
              ? "VeSync did not report which version is the latest."
              : firmware.data.latest === firmware.data.current
                ? "This is the latest version VeSync offers."
                : `VeSync offers version ${firmware.data.latest}. Install it from the VeSync app.`}
          </p>
        </>
      )}
    </Section>
  );
}
