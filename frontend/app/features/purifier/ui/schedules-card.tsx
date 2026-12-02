import { useQuery } from "@tanstack/react-query";

import { schedulesQueryOptions } from "@/features/purifier/api/schedules";
import { MODES } from "@/features/purifier/copy";
import { ErrorDetails } from "@/shared/ui/error-details";
import { Section } from "@/shared/ui/section";

import type { components } from "@generated/api/schema";

type Schedule = components["schemas"]["Schedule"];
type ScheduleAction = components["schemas"]["ScheduleAction"];

const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const SECONDS_PER_MINUTE = 60;
const SECONDS_PER_HOUR = 60 * SECONDS_PER_MINUTE;

export function SchedulesCard({ deviceId }: { deviceId: string }) {
  const schedules = useQuery(schedulesQueryOptions(deviceId));

  return (
    <Section title="Schedules">
      {schedules.isPending ? (
        <p role="status" className="text-sm text-base-content/70">
          Loading schedules…
        </p>
      ) : schedules.isError ? (
        <ErrorDetails error={schedules.error} onRetry={() => void schedules.refetch()} />
      ) : schedules.data.length === 0 ? (
        <p className="text-sm text-base-content/70">No saved schedules.</p>
      ) : (
        <ul className="divide-y divide-base-300">
          {schedules.data.map((schedule) => (
            <li key={schedule.id} className="py-3 first:pt-0 last:pb-0">
              <ScheduleEntry schedule={schedule} />
            </li>
          ))}
        </ul>
      )}
    </Section>
  );
}

function ScheduleEntry({ schedule }: { schedule: Schedule }) {
  const days = WEEKDAYS.filter((_, index) => (schedule.repeat & (2 ** (index + 1))) !== 0);
  const repeat =
    days.length === 0 ? "Once" : days.length === WEEKDAYS.length ? "Every day" : days.join(", ");
  const name = schedule.name?.trim();
  const title = scheduleTime(schedule);

  return (
    <div className="space-y-1">
      <div className="flex flex-wrap items-baseline gap-x-3">
        <span className="font-semibold tabular-nums">{name ? `${name} · ${title}` : title}</span>
        <span className="text-sm text-base-content/70">
          {schedule.enabled ? "Enabled" : "Disabled"}
        </span>
      </div>
      <p className="text-sm text-base-content/70">
        {[repeat, ...schedule.startAct.map(actionLabel)].join(" · ")}
      </p>
      <details className="text-sm">
        <summary className="cursor-pointer text-base-content/70">VeSync schedule data</summary>
        <pre className="mt-2 overflow-x-auto rounded-field bg-base-200 p-3 text-xs">
          {JSON.stringify(schedule, null, 2)}
        </pre>
      </details>
    </div>
  );
}

function scheduleTime(schedule: Schedule) {
  const sun = schedule.sunEvt;
  if (sun != null) {
    const event = sun.isRise ? "Sunrise" : "Sunset";
    if (sun.ofsSec === 0) return event;
    const minutes = Math.abs(sun.ofsSec) / SECONDS_PER_MINUTE;
    return `${minutes} min ${sun.ofsSec < 0 ? "before" : "after"} ${event.toLowerCase()}`;
  }
  const seconds = schedule.tmgEvt?.clkSec;
  if (seconds == null) return `Schedule ${schedule.id}`;
  const hours = Math.floor(seconds / SECONDS_PER_HOUR);
  const minutes = Math.floor((seconds % SECONDS_PER_HOUR) / SECONDS_PER_MINUTE);
  return `${String(hours).padStart(2, "0")}:${String(minutes).padStart(2, "0")}`;
}

function actionLabel({ type, act }: ScheduleAction) {
  if (type === "powerSwitch" && (act === 0 || act === 1)) return act === 1 ? "Power on" : "Standby";
  if (type === "screenSwitch" && (act === 0 || act === 1))
    return `Display ${act === 1 ? "on" : "off"}`;
  if (type === "workMode" && typeof act === "string" && Object.hasOwn(MODES, act)) {
    return MODES[act as keyof typeof MODES].label;
  }
  return `${type} ${JSON.stringify(act)}`;
}
