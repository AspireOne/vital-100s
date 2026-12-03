import { useQuery } from "@tanstack/react-query";
import { useRef, useState } from "react";

import {
  schedulesQueryOptions,
  useScheduleCommand,
  type Schedule,
} from "@/features/purifier/api/schedules";
import { MODES, SPEEDS } from "@/features/purifier/copy";
import { formatClock, SECONDS_PER_MINUTE, WEEKDAYS } from "@/features/purifier/schedule-time";
import { ScheduleEditor, type SchedulePlan } from "@/features/purifier/ui/schedule-editor";
import { ErrorDetails } from "@/shared/ui/error-details";
import { Section } from "@/shared/ui/section";

import type { components } from "@generated/api/schema";

type ScheduleAction = components["schemas"]["ScheduleAction"];

const FIXED_TIME = 0;

export function SchedulesCard({ deviceId }: { deviceId: string }) {
  const schedules = useQuery(schedulesQueryOptions(deviceId));
  const command = useScheduleCommand(deviceId);
  const [editor, setEditor] = useState<"new" | Schedule | null>(null);
  const [deleting, setDeleting] = useState<Schedule | null>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const closeEditor = () => setEditor(null);

  function save(plan: SchedulePlan, existing?: Schedule) {
    const { behavior, ...fields } = plan;
    if (existing == null) {
      if (behavior == null) throw new Error("A new schedule needs actions.");
      command.mutate({ kind: "create", plan: { ...fields, behavior } }, { onSuccess: closeEditor });
      return;
    }
    const patch = {
      clockSeconds:
        fields.clockSeconds !== existing.tmgEvt?.clkSec ? fields.clockSeconds : undefined,
      repeat: fields.repeat !== existing.repeat ? fields.repeat : undefined,
      enabled: fields.enabled !== existing.enabled ? fields.enabled : undefined,
      behavior,
    };
    if (Object.values(patch).every((value) => value === undefined)) {
      closeEditor();
      return;
    }
    command.mutate({ kind: "update", scheduleId: existing.id, patch }, { onSuccess: closeEditor });
  }

  return (
    <Section
      title="Schedules"
      aside={
        schedules.isSuccess &&
        editor == null && (
          <button
            type="button"
            className="btn btn-outline btn-sm"
            disabled={command.isPending}
            onClick={() => setEditor("new")}
          >
            Add schedule
          </button>
        )
      }
    >
      {editor === "new" && (
        <ScheduleEditor onSave={save} onCancel={closeEditor} busy={command.isPending} />
      )}
      {schedules.isPending ? (
        <p role="status" className="text-sm text-base-content/70">
          Loading schedules…
        </p>
      ) : schedules.isError ? (
        <ErrorDetails error={schedules.error} onRetry={() => void schedules.refetch()} />
      ) : schedules.data.length === 0 ? (
        editor == null && <p className="text-sm text-base-content/70">No saved schedules.</p>
      ) : (
        <ul className="divide-y divide-base-300">
          {schedules.data.map((schedule) => (
            <li key={schedule.id} className="py-3 first:pt-0 last:pb-0">
              <ScheduleEntry schedule={schedule} />
              {editor != null && editor !== "new" && editor.id === schedule.id ? (
                <ScheduleEditor
                  schedule={editor}
                  onSave={(plan) => save(plan, editor)}
                  onCancel={closeEditor}
                  busy={command.isPending}
                />
              ) : (
                <div className="mt-2 flex flex-wrap gap-2">
                  {schedule.type === FIXED_TIME && schedule.tmgEvt != null && (
                    <button
                      type="button"
                      className="btn btn-outline btn-sm"
                      disabled={command.isPending || editor != null}
                      onClick={() => setEditor(schedule)}
                    >
                      Edit
                    </button>
                  )}
                  <button
                    type="button"
                    className="btn btn-outline btn-sm"
                    disabled={command.isPending || editor != null}
                    onClick={() =>
                      command.mutate({
                        kind: "update",
                        scheduleId: schedule.id,
                        patch: { enabled: !schedule.enabled },
                      })
                    }
                  >
                    {schedule.enabled ? "Disable" : "Enable"}
                  </button>
                  {schedule.delLock !== true && (
                    <button
                      type="button"
                      className="btn btn-ghost btn-sm"
                      disabled={command.isPending || editor != null}
                      onClick={() => {
                        setDeleting(schedule);
                        dialog.current?.showModal();
                      }}
                    >
                      Delete…
                    </button>
                  )}
                </div>
              )}
            </li>
          ))}
        </ul>
      )}
      <dialog
        ref={dialog}
        className="modal modal-bottom sm:modal-middle"
        onClose={() => setDeleting(null)}
      >
        <form method="dialog" className="modal-box">
          <h3 className="text-lg font-semibold">Delete this schedule?</h3>
          {deleting != null && (
            <p className="pt-3">{deleting.name?.trim() || scheduleTime(deleting)}</p>
          )}
          <div className="modal-action">
            <button type="submit" className="btn">
              Cancel
            </button>
            <button
              type="submit"
              className="btn btn-error"
              onClick={() => {
                if (deleting != null) command.mutate({ kind: "delete", scheduleId: deleting.id });
              }}
            >
              Delete schedule
            </button>
          </div>
        </form>
        <form method="dialog" className="modal-backdrop">
          <button type="submit">Close</button>
        </form>
      </dialog>
    </Section>
  );
}

function ScheduleEntry({ schedule }: { schedule: Schedule }) {
  const days = WEEKDAYS.filter(({ mask }) => (schedule.repeat & mask) !== 0).map(
    ({ label }) => label,
  );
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
  return formatClock(seconds);
}

function actionLabel({ type, act, params }: ScheduleAction) {
  if (type === "powerSwitch" && (act === 0 || act === 1)) return act === 1 ? "Power on" : "Standby";
  if (type === "screenSwitch" && (act === 0 || act === 1))
    return `Display ${act === 1 ? "on" : "off"}`;
  if (type === "workMode" && typeof act === "string" && Object.hasOwn(MODES, act)) {
    if (act === "manual") {
      const speed = SPEEDS.find(({ value }) => value === params?.["manualSpeedLevel"]);
      if (speed != null) return `Manual (${speed.name})`;
    }
    return MODES[act as keyof typeof MODES].label;
  }
  return `${type} ${JSON.stringify(act)}`;
}
