import { useState } from "react";

import { MODE_ORDER, MODES, SPEEDS } from "@/features/purifier/copy";
import {
  formatClock,
  SECONDS_PER_HOUR,
  SECONDS_PER_MINUTE,
  WEEKDAYS,
} from "@/features/purifier/schedule-time";
import { formText } from "@/shared/form";

import type { Schedule, ScheduleCreate } from "@/features/purifier/api/schedules";

export type SchedulePlan = Omit<ScheduleCreate, "behavior"> & {
  behavior?: ScheduleCreate["behavior"];
};

const DEFAULT_TIME = "08:00";

export function ScheduleEditor({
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
