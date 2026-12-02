import { AIR_QUALITY_LEVELS } from "@/features/purifier/copy";
import { formatDuration } from "@/shared/format";
import { useNow } from "@/shared/hooks/use-now";
import { Section } from "@/shared/ui/section";

import type { DeviceState, PurifierStatus } from "@/features/purifier/api/device-state";
import type { Device } from "@/features/purifier/device-context";

type Row = { label: string; value: string; description: string };

const SPEED_SCALE = "The four steps are 1 low, 2 medium, 3 high and 4 turbo.";

/** Every reading, with its raw value where an interpretation could hide it. */
export function ReportedDataCard({ device, state }: { device: Device; state: DeviceState }) {
  const efficient = state.status?.efficientHighSpeed;
  const counting = efficient != null && efficient.remainingSeconds > 0;
  const now = useNow(1000, counting);

  return (
    <Section title="Reported data">
      <dl className="flex flex-col divide-y divide-base-300">
        {rows(device, state.status, now).map((row) => (
          <div
            key={row.label}
            className="grid gap-x-4 py-2.5 first:pt-0 last:pb-0 sm:grid-cols-[1fr_auto]"
          >
            <dt className="font-medium">{row.label}</dt>
            <dd className="tabular-nums sm:row-span-2 sm:text-right">{row.value}</dd>
            <dd className="text-sm text-base-content/60">{row.description}</dd>
          </div>
        ))}
      </dl>
    </Section>
  );
}

function rows(device: Device, status: PurifierStatus | null, now: number): Row[] {
  const modelRow: Row = {
    label: "Model",
    value: device.model,
    description: "VeSync model code, including the regional suffix.",
  };
  if (status == null) return [modelRow];

  const level =
    status.airQualityLevel == null ? null : AIR_QUALITY_LEVELS[status.airQualityLevel - 1];
  const efficient = status.efficientHighSpeed;
  const optional: Row[] = [
    { label: "PM1", value: unit(status.pm1, "µg/m³"), description: "Particles up to 1 µm." },
    { label: "PM10", value: unit(status.pm10, "µg/m³"), description: "Particles up to 10 µm." },
    {
      label: "Air quality percentage",
      value: unit(status.airQualityPercent, "%"),
      description: "Reported by some firmware.",
    },
    {
      label: "Filter cover",
      value: status.filterCoverOpen == null ? "–" : status.filterCoverOpen ? "Open" : "Closed",
      description: "Reported by some firmware.",
    },
    {
      label: "Fan angle",
      value: status.fanRotateAngle == null ? "–" : String(status.fanRotateAngle),
      description: "Reported by some firmware.",
    },
  ].filter((row) => row.value !== "–");

  return [
    modelRow,
    {
      label: "PM2.5",
      value: unit(status.pm25, "µg/m³"),
      description:
        "Fine particles. WHO guidelines: 15 µg/m³ over 24 hours, 5 µg/m³ over a year. U.S. EPA 24-hour ranges: 0–9 good, 9.1–35.4 moderate, 35.5 and above unhealthy for sensitive groups or worse.",
    },
    {
      label: "Air quality level",
      value:
        status.airQualityLevel == null
          ? "–"
          : `${status.airQualityLevel} of ${AIR_QUALITY_LEVELS.length}${level == null ? "" : ` · ${level.label}`}`,
      description: "Levoit’s own indicator, from 1 (very good).",
    },
    {
      label: "Saved manual speed",
      value: status.manualSpeed == null ? "–" : String(status.manualSpeed),
      description: `The speed Manual mode runs at. ${SPEED_SCALE}`,
    },
    {
      label: "Fan speed",
      value: status.fanSpeed == null ? "–" : String(status.fanSpeed),
      description: `The speed the fan reports. ${SPEED_SCALE} Standby and automatic modes can report other values.`,
    },
    {
      label: "Display lit now",
      value: yesNo(status.displayLit),
      description: "Whether the panel is lit right now, as opposed to the display setting.",
    },
    {
      label: "Light sensor",
      value:
        status.ambientLight == null
          ? "–"
          : `${status.ambientLight}${status.ambientLight === 0 ? " · No light" : status.ambientLight === 1 ? " · Light" : ""}`,
      description: "0 means no light detected and 1 means light. Other values are undocumented.",
    },
    {
      label: "Efficient high-speed time left",
      value:
        efficient == null
          ? "–"
          : formatDuration(
              efficient.remainingSeconds - (now - new Date(efficient.measuredAt).getTime()) / 1000,
            ),
      description:
        "Efficient Auto first runs at high speed for a time based on the room size, then follows the air quality.",
    },
    {
      label: "Device error code",
      value:
        status.errorCode == null
          ? "–"
          : `${status.errorCode} · ${status.errorCode === 0 ? "No fault" : "Fault reported"}`,
      description:
        "A hardware issue, such as a dust sensor fault, sets an error. The codes are undocumented for this model.",
    },
    {
      label: "Saved schedules",
      value: status.scheduleCount == null ? "–" : String(status.scheduleCount),
      description: "Schedules stored by VeSync. Manage them in the VeSync app.",
    },
    ...optional,
  ];
}

function unit(value: number | null, suffix: string) {
  return value == null ? "–" : `${value} ${suffix}`;
}

function yesNo(value: boolean | null) {
  return value == null ? "–" : value ? "Yes" : "No";
}
