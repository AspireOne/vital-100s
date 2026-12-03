import { useQuery } from "@tanstack/react-query";
import { useRef, useState } from "react";

import {
  schedulesQueryOptions,
  useScheduleCommand,
  type Schedule,
  type ScheduleCreate,
} from "@/features/purifier/api/schedules";
import { MODE_ORDER, MODES, SPEEDS } from "@/features/purifier/copy";
import { formText } from "@/shared/form";
import { ErrorDetails } from "@/shared/ui/error-details";
import { Section } from "@/shared/ui/section";

import type { components } from "@generated/api/schema";

type ScheduleAction = components["schemas"]["ScheduleAction"];
type SchedulePlan = Omit<ScheduleCreate, "behavior"> & { behavior?: ScheduleCreate["behavior"] };

const WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].map((label, index) => ({
  label,
  mask: 2 ** (index + 1),
}));
const SECONDS_PER_MINUTE = 60;
const SECONDS_PER_HOUR = 60 * SECONDS_PER_MINUTE;
const FIXED_TIME = 0;
const DEFAULT_TIME = "08:00";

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

function ScheduleEditor({
  schedule,
  onSave,
  onCancel,
  busy,
}: {
  schedule?: Schedule;
  onSave: (plan: SchedulePlan) => void;
  onCancel: () => void;
  busy: boolean;
}) {
  const creating = schedule == null;
  const actions = schedule?.startAct;
  const [replaceActions, setReplaceActions] = useState(creating);
  const [on, setOn] = useState(actions?.find(({ type }) => type === "powerSwitch")?.act !== 0);
  const modeAction = actions?.find(({ type }) => type === "workMode");
  const [mode, setMode] = useState<(typeof MODE_ORDER)[number] | "">(
    MODE_ORDER.find((item) => item === modeAction?.act) ?? "",
  );
  const existingDisplay = actions?.find(({ type }) => type === "screenSwitch")?.act;
  const previousSpeed = modeAction?.params?.["manualSpeedLevel"];
  const clockSeconds = schedule?.tmgEvt?.clkSec;

  return (
    <form
      className="mt-3 rounded-field border border-base-300 p-3"
      aria-label={creating ? "New schedule" : "Edit schedule"}
      onSubmit={(event) => {
        event.preventDefault();
        const form = event.currentTarget;
        const values = new FormData(form);
        const [hours = 0, minutes = 0, seconds = 0] = formText(form, "clock")
          .split(":")
          .map(Number);
        const display = values.get("display");
        onSave({
          clockSeconds: hours * SECONDS_PER_HOUR + minutes * SECONDS_PER_MINUTE + seconds,
          repeat: values.getAll("days").reduce((mask, day) => mask | Number(day), 0),
          enabled: values.has("enabled"),
          behavior: replaceActions
            ? {
                on,
                mode: on && mode !== "" ? mode : undefined,
                manualSpeed:
                  on && mode === "manual" ? Number(values.get("manualSpeed")) : undefined,
                display: on && (display === "1" || display === "0") ? display === "1" : undefined,
              }
            : undefined,
        });
      }}
    >
      <fieldset disabled={busy} className="space-y-3">
        <label className="fieldset max-w-xs">
          <span className="font-medium">Time</span>
          <input
            name="clock"
            type="time"
            step={1}
            required
            className="input w-full"
            defaultValue={clockSeconds == null ? DEFAULT_TIME : formatClock(clockSeconds)}
          />
        </label>
        <fieldset className="fieldset">
          <legend className="fieldset-legend">Repeat days</legend>
          <div className="flex flex-wrap gap-x-3 gap-y-2">
            {WEEKDAYS.map(({ label, mask }) => (
              <label key={mask} className="label">
                <input
                  type="checkbox"
                  name="days"
                  value={mask}
                  className="checkbox checkbox-sm"
                  defaultChecked={((schedule?.repeat ?? 0) & mask) !== 0}
                />{" "}
                {label}
              </label>
            ))}
          </div>
          <p className="text-base-content/70">Leave days clear to run once.</p>
        </fieldset>
        <label className="label">
          <input
            type="checkbox"
            name="enabled"
            className="toggle toggle-sm"
            defaultChecked={schedule?.enabled ?? true}
          />{" "}
          Enabled
        </label>
        {!creating && (
          <label className="label">
            <input
              type="checkbox"
              className="checkbox checkbox-sm"
              checked={replaceActions}
              onChange={(event) => setReplaceActions(event.target.checked)}
            />{" "}
            Change actions
          </label>
        )}
        {replaceActions && (
          <div className="grid gap-2 sm:grid-cols-2">
            <label className="fieldset">
              <span>Power</span>
              <select
                className="select w-full"
                value={on ? "on" : "off"}
                onChange={(event) => setOn(event.target.value === "on")}
              >
                <option value="on">Power on</option>
                <option value="off">Standby</option>
              </select>
            </label>
            {on && (
              <>
                <label className="fieldset">
                  <span>Mode</span>
                  <select
                    className="select w-full"
                    value={mode}
                    onChange={(event) =>
                      setMode(MODE_ORDER.find((item) => item === event.target.value) ?? "")
                    }
                  >
                    <option value="">Keep current</option>
                    {MODE_ORDER.map((item) => (
                      <option key={item} value={item}>
                        {MODES[item].label}
                      </option>
                    ))}
                  </select>
                </label>
                {mode === "manual" && (
                  <label className="fieldset">
                    <span>Fan speed</span>
                    <select
                      name="manualSpeed"
                      className="select w-full"
                      defaultValue={
                        typeof previousSpeed === "number" ? previousSpeed : SPEEDS[0].value
                      }
                    >
                      {SPEEDS.map(({ value, name }) => (
                        <option key={value} value={value}>
                          {name}
                        </option>
                      ))}
                    </select>
                  </label>
                )}
                <label className="fieldset">
                  <span>Display lights</span>
                  <select
                    name="display"
                    className="select w-full"
                    defaultValue={
                      existingDisplay === 1 || existingDisplay === 0 ? String(existingDisplay) : ""
                    }
                  >
                    <option value="">Keep current</option>
                    <option value="1">On</option>
                    <option value="0">Off</option>
                  </select>
                </label>
              </>
            )}
          </div>
        )}
      </fieldset>
      <div className="mt-3 flex flex-wrap justify-end gap-2">
        <button type="button" className="btn btn-outline" disabled={busy} onClick={onCancel}>
          Cancel
        </button>
        <button type="submit" className="btn btn-primary" disabled={busy}>
          {busy && <span className="loading loading-xs loading-spinner" />} Save schedule
        </button>
      </div>
    </form>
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

function formatClock(seconds: number) {
  const hours = Math.floor(seconds / SECONDS_PER_HOUR);
  const minutes = Math.floor((seconds % SECONDS_PER_HOUR) / SECONDS_PER_MINUTE);
  const remaining = seconds % SECONDS_PER_MINUTE;
  const parts = remaining === 0 ? [hours, minutes] : [hours, minutes, remaining];
  return parts.map((value) => String(value).padStart(2, "0")).join(":");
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
