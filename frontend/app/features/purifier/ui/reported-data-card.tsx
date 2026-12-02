import {
  AIR_QUALITY_LEVELS,
  AUTO_PROFILES,
  MODES,
  SETTING_NAMES,
  SPEEDS,
} from "@/features/purifier/copy";
import { remainingSeconds, sqftToSqm } from "@/features/purifier/readings";
import { formatDuration } from "@/shared/format";
import { useNow } from "@/shared/hooks/use-now";
import { Section } from "@/shared/ui/section";

import type { DeviceState, PurifierStatus } from "@/features/purifier/api/device-state";
import type { components } from "@generated/api/schema";

type Countdown = components["schemas"]["Countdown"];
type Row = { field: string; label: string; value: string; description: string };
type Group = { title: string; rows: Row[] };

const SPEED_SCALE = "The four steps are 1 low, 2 medium, 3 high and 4 turbo.";
const timeFormat = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "medium" });
const SLEEP_FIELDS = [
  ["sleepPreferenceType", "Profile", "Default or custom Sleep mode."],
  ["cleaningBeforeBedSwitch", "Cleaning before bed", "1 enables this stage, and 0 disables it."],
  ["cleaningBeforeBedSpeedLevel", "Cleaning speed", "0 is minimum speed. " + SPEED_SCALE],
  ["cleaningBeforeBedMinutes", "Cleaning duration", "Minutes of cleaning before bed."],
  ["whiteNoiseSleepAidSwitch", "White-noise sleep aid", "1 enables this stage, and 0 disables it."],
  ["whiteNoiseSleepAidSpeedLevel", "White-noise speed", "0 is minimum speed. " + SPEED_SCALE],
  ["whiteNoiseSleepAidMinutes", "White-noise duration", "Minutes of white-noise fan operation."],
  ["duringSleepSpeedLevel", "Sleep speed", "0 is minimum speed, and 5 is Auto. " + SPEED_SCALE],
  ["duringSleepMinutes", "Sleep duration", "Minutes in the sleep stage."],
  ["afterWakeUpPowerSwitch", "Wake power", "1 keeps the purifier on, and 0 puts it in standby."],
  ["afterWakeUpWorkMode", "Wake mode", "Operating mode after waking if the purifier stays on."],
  ["afterWakeUpFanSpeedLevel", "Wake speed", "Used when the wake mode is Manual. " + SPEED_SCALE],
] as const;

/**
 * Every field of the device state, by its API name. Values stay as reported; an
 * interpretation, where one helps, follows the raw value.
 */
export function ReportedDataCard({ state }: { state: DeviceState }) {
  const status = state.status;
  const counting = [status?.timer, status?.efficientHighSpeed].some(
    (countdown) => countdown != null && countdown.remainingSeconds > 0,
  );
  const now = useNow(1000, counting);

  return (
    <Section title="All data">
      <p className="text-sm text-base-content/70">
        The status includes changes VeSync accepted but does not report yet. The VeSync status
        response below shows what VeSync itself reports.
      </p>
      {/* Below md, each row stacks its cells, as three columns do not fit a phone. daisyUI
          draws row dividers on the cells, so stacked cells other than the last drop theirs. */}
      <div className="md:max-h-128 md:overflow-y-auto">
        <table className="table-pin-rows table table-sm">
          <thead className="max-md:hidden">
            <tr>
              <th>Field</th>
              <th>Value</th>
              <th>Description</th>
            </tr>
          </thead>
          {groups(state, now).map((group) => (
            <tbody key={group.title}>
              <tr>
                <th colSpan={3} className="bg-base-200 text-base-content/70">
                  {group.title}
                </th>
              </tr>
              {group.rows.map((row) => (
                <tr key={row.field} className="align-top max-md:flex max-md:flex-col max-md:py-2">
                  <td className="max-md:border-b-0 max-md:py-0.5 md:whitespace-nowrap">
                    <span className="font-medium">{row.label}</span>{" "}
                    <code className="text-xs text-base-content/50">{row.field}</code>
                  </td>
                  <td className="break-words tabular-nums max-md:border-b-0 max-md:py-0.5">
                    {row.value}
                  </td>
                  <td className="text-base-content/60 max-md:py-0.5">{row.description}</td>
                </tr>
              ))}
            </tbody>
          ))}
        </table>
      </div>
    </Section>
  );
}

function groups(state: DeviceState, now: number): Group[] {
  const { device, status } = state;
  const result: Group[] = [
    {
      title: "Device",
      rows: [
        {
          field: "device.name",
          label: "Name",
          value: device.name,
          description: "Name set in the VeSync app.",
        },
        {
          field: "device.model",
          label: "Model",
          value: device.model,
          description: "VeSync model code, including the regional suffix.",
        },
        {
          field: "device.id",
          label: "CID",
          value: device.id,
          description: "VeSync's identifier of this purifier.",
        },
      ],
    },
    {
      title: "Status read",
      rows: [
        {
          field: "readAt",
          label: "Read at",
          value: state.readAt == null ? "not yet" : timeFormat.format(new Date(state.readAt)),
          description: "When the server received the latest status from VeSync.",
        },
        {
          field: "pending",
          label: "Not reported yet",
          value:
            state.pending.length === 0
              ? "none"
              : state.pending
                  .map(
                    (pending) =>
                      `${SETTING_NAMES[pending.setting]} (${timeFormat.format(new Date(pending.acceptedAt))})`,
                  )
                  .join(", "),
          description:
            "Changes VeSync accepted at the given time that its status does not show yet.",
        },
        {
          field: "expired",
          label: "Never reported",
          value:
            state.expired == null
              ? "none"
              : `${state.expired.settings.map((setting) => SETTING_NAMES[setting]).join(", ")} (${timeFormat.format(new Date(state.expired.at))})`,
          description:
            "Accepted changes VeSync still reported differently when the server stopped waiting.",
        },
        {
          field: "error",
          label: "Read error",
          value: state.error == null ? "none" : `${state.error.code}: ${state.error.message}`,
          description: "Why the latest status read failed, if it did.",
        },
      ],
    },
  ];
  if (status != null) {
    result.push(
      { title: "Readings", rows: readings(status, now) },
      { title: "Settings", rows: settings(status, now) },
    );
    const preference = status.sleepPreference;
    if (preference != null) {
      result.push({
        title: "Sleep settings",
        rows: SLEEP_FIELDS.map(([key, label, description]) => ({
          field: `sleepPreference.${key}`,
          label,
          value: String(preference[key]),
          description,
        })),
      });
    }
  }
  return result;
}

function readings(status: PurifierStatus, now: number): Row[] {
  const level =
    status.airQualityLevel == null ? null : AIR_QUALITY_LEVELS[status.airQualityLevel - 1];
  const fan = SPEEDS.find((step) => step.value === status.fanSpeed);
  return [
    {
      field: "pm25",
      label: "PM2.5",
      value: unit(status.pm25, "µg/m³"),
      description:
        "Fine particles. WHO guidelines: 15 µg/m³ over 24 hours, 5 µg/m³ over a year. U.S. EPA 24-hour ranges: 0–9 good, 9.1–35.4 moderate, 35.5 and above unhealthy for sensitive groups or worse.",
    },
    {
      field: "pm1",
      label: "PM1",
      value: unit(status.pm1, "µg/m³"),
      description: "Particles up to 1 µm. Firmware 2.0.00 does not report it.",
    },
    {
      field: "pm10",
      label: "PM10",
      value: unit(status.pm10, "µg/m³"),
      description: "Particles up to 10 µm. Firmware 2.0.00 does not report it.",
    },
    {
      field: "airQualityLevel",
      label: "Air quality level",
      value:
        status.airQualityLevel == null
          ? "–"
          : `${status.airQualityLevel}${level == null ? "" : ` · ${level.label}`}`,
      description: `Levoit's own indicator, from 1 (very good) to ${AIR_QUALITY_LEVELS.length}.`,
    },
    {
      field: "airQualityPercent",
      label: "Air quality percentage",
      value: unit(status.airQualityPercent, "%"),
      description: "Firmware 2.0.00 does not report it.",
    },
    {
      field: "fanSpeed",
      label: "Fan speed",
      value:
        status.fanSpeed == null ? "–" : `${status.fanSpeed}${fan == null ? "" : ` · ${fan.name}`}`,
      description: `The speed the fan reports. ${SPEED_SCALE} Standby and automatic modes can report other values.`,
    },
    {
      field: "filterLifePercent",
      label: "Filter life",
      value: unit(status.filterLifePercent, "%"),
      description: "Remaining filter life, estimated by VeSync.",
    },
    {
      field: "displayLit",
      label: "Display lit",
      value: yesNo(status.displayLit),
      description: "Whether the panel is lit right now, as opposed to the display setting.",
    },
    {
      field: "ambientLight",
      label: "Light sensor",
      value:
        status.ambientLight == null
          ? "–"
          : `${status.ambientLight}${status.ambientLight === 0 ? " · No light" : status.ambientLight === 1 ? " · Light" : ""}`,
      description: "0 means no light detected and 1 means light. Other values are undocumented.",
    },
    {
      field: "efficientHighSpeed",
      label: "Efficient high-speed time left",
      value: countdown(status.efficientHighSpeed, now),
      description:
        "Efficient Auto first runs at high speed for a time based on the room size, then follows the air quality.",
    },
    {
      field: "errorCode",
      label: "Device error code",
      value:
        status.errorCode == null
          ? "–"
          : `${status.errorCode} · ${status.errorCode === 0 ? "No fault" : "Fault reported"}`,
      description:
        "A hardware issue, such as a dust sensor fault, sets an error. The codes are undocumented for this model.",
    },
    {
      field: "filterCoverOpen",
      label: "Filter cover open",
      value: yesNo(status.filterCoverOpen),
      description: "Firmware 2.0.00 does not report it.",
    },
    {
      field: "fanRotateAngle",
      label: "Fan angle",
      value: status.fanRotateAngle == null ? "–" : String(status.fanRotateAngle),
      description: "Firmware 2.0.00 does not report it.",
    },
  ];
}

function settings(status: PurifierStatus, now: number): Row[] {
  return [
    {
      field: "power",
      label: "Power",
      value: status.power ? "On" : "Standby",
      description: "On, or standby.",
    },
    {
      field: "mode",
      label: "Mode",
      value: status.mode == null ? "–" : `${status.mode} · ${MODES[status.mode].label}`,
      description: "Fan mode.",
    },
    {
      field: "manualSpeed",
      label: "Manual speed",
      value: status.manualSpeed == null ? "–" : String(status.manualSpeed),
      description: `The speed Manual mode runs at, kept while other modes run. ${SPEED_SCALE}`,
    },
    {
      field: "autoProfile",
      label: "Auto profile",
      value:
        status.autoProfile == null
          ? "–"
          : `${status.autoProfile} · ${AUTO_PROFILES[status.autoProfile].label}`,
      description: "How Auto mode follows the air quality.",
    },
    {
      field: "roomSizeSqft",
      label: "Room size",
      value:
        status.roomSizeSqft == null
          ? "–"
          : `${status.roomSizeSqft} ft² · ${sqftToSqm(status.roomSizeSqft).toFixed(1)} m²`,
      description: "Used by Efficient Auto only. VeSync stores square feet.",
    },
    {
      field: "display",
      label: "Display lights",
      value: onOff(status.display),
      description: "The display setting.",
    },
    {
      field: "lightDetection",
      label: "Light detection",
      value: onOff(status.lightDetection),
      description: "Lets room light control the panel.",
    },
    {
      field: "childLock",
      label: "Panel lock",
      value: onOff(status.childLock),
      description: "Locks the purifier's buttons.",
    },
    {
      field: "timer",
      label: "Off timer",
      value: countdown(status.timer, now),
      description: "Time until standby. 0:00:00 means no timer.",
    },
    {
      field: "scheduleCount",
      label: "Saved schedules",
      value: status.scheduleCount == null ? "–" : String(status.scheduleCount),
      description: "Schedules stored by VeSync. The Purifier page shows their details.",
    },
  ];
}

/** Time left now, then the raw seconds and when VeSync measured them. */
function countdown(value: Countdown | null, now: number) {
  if (value == null) return "–";
  return `${formatDuration(remainingSeconds(value, now))} (${value.remainingSeconds} s at ${timeFormat.format(new Date(value.measuredAt))})`;
}

function unit(value: number | null, suffix: string) {
  return value == null ? "–" : `${value} ${suffix}`;
}

function yesNo(value: boolean | null) {
  return value == null ? "–" : value ? "Yes" : "No";
}

function onOff(value: boolean | null) {
  return value == null ? "–" : value ? "On" : "Off";
}
