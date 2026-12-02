import { useState } from "react";

import { setSleepPreference, useDeviceCommand } from "@/features/purifier/api/commands";
import { MODES, SPEEDS } from "@/features/purifier/copy";
import { PendingMark } from "@/features/purifier/ui/pending-mark";
import { Section } from "@/shared/ui/section";

import type { DeviceState } from "@/features/purifier/api/device-state";
import type { components } from "@generated/api/schema";

type SleepPreference = components["schemas"]["SleepPreference"];

const PREPARATION_STEPS = [
  {
    label: "Cleaning before bed",
    flag: "cleaningBeforeBedSwitch",
    speed: "cleaningBeforeBedSpeedLevel",
    minutes: "cleaningBeforeBedMinutes",
  },
  {
    label: "White-noise sleep aid",
    flag: "whiteNoiseSleepAidSwitch",
    speed: "whiteNoiseSleepAidSpeedLevel",
    minutes: "whiteNoiseSleepAidMinutes",
  },
] as const;
const MAX_PREPARATION_MINUTES = 4 * 60 - 1;
const MAX_SLEEP_MINUTES = 12 * 60 - 1;
const MINIMUM_SPEED = { value: 0, name: "Minimum" };
const AUTO_SPEED = { value: 5, name: "Auto" };
const PREPARATION_SPEEDS = [MINIMUM_SPEED, ...SPEEDS];
const SLEEP_SPEEDS = [...PREPARATION_SPEEDS, AUTO_SPEED];
const WAKE_MODES = ["auto", "manual", "pet"] as const;

export function SleepSettingsCard({
  deviceId,
  state,
  preference,
}: {
  deviceId: string;
  state: DeviceState;
  preference: SleepPreference;
}) {
  const [changes, setChanges] = useState<Partial<SleepPreference> | null>(null);
  const draft = changes == null ? null : { ...preference, ...changes };
  const save = useDeviceCommand(deviceId, "Sleep settings change", setSleepPreference);
  const update = <Key extends keyof SleepPreference>(key: Key, value: SleepPreference[Key]) =>
    setChanges((current) => (current == null ? null : { ...current, [key]: value }));

  return (
    <Section
      title={
        <>
          Sleep settings <PendingMark state={state} setting="sleepPreference" />
        </>
      }
      aside={
        draft == null && (
          <button type="button" className="btn btn-outline btn-sm" onClick={() => setChanges({})}>
            Edit
          </button>
        )
      }
    >
      {draft == null ? (
        <SleepSummary preference={preference} />
      ) : (
        <form
          className="space-y-3"
          onSubmit={(event) => {
            event.preventDefault();
            const next =
              draft.sleepPreferenceType === "custom"
                ? draft
                : { ...preference, sleepPreferenceType: draft.sleepPreferenceType };
            save.mutate(next, { onSuccess: () => setChanges(null) });
          }}
        >
          <label className="fieldset max-w-xs">
            <span className="font-medium">Sleep profile</span>
            <select
              className="select w-full"
              value={draft.sleepPreferenceType}
              disabled={save.isPending}
              onChange={(event) =>
                update(
                  "sleepPreferenceType",
                  event.target.value === "custom" ? "custom" : "default",
                )
              }
            >
              <option value="default">Default</option>
              <option value="custom">Custom</option>
            </select>
          </label>
          <div className="grid gap-3 sm:grid-cols-2">
            {PREPARATION_STEPS.map((step) => (
              <fieldset
                key={step.flag}
                className="fieldset rounded-field border border-base-300 p-3"
                disabled={save.isPending || draft.sleepPreferenceType === "default"}
              >
                <legend className="fieldset-legend">{step.label}</legend>
                <label className="label">
                  <input
                    type="checkbox"
                    className="toggle toggle-sm"
                    checked={draft[step.flag] === 1}
                    onChange={(event) => update(step.flag, event.target.checked ? 1 : 0)}
                  />{" "}
                  Enabled
                </label>
                <SpeedSelect
                  value={draft[step.speed]}
                  options={PREPARATION_SPEEDS}
                  onChange={(speed) => update(step.speed, speed)}
                />
                <MinutesInput
                  value={draft[step.minutes]}
                  max={MAX_PREPARATION_MINUTES}
                  onChange={(minutes) => update(step.minutes, minutes)}
                />
              </fieldset>
            ))}
            <fieldset
              className="fieldset rounded-field border border-base-300 p-3"
              disabled={save.isPending || draft.sleepPreferenceType === "default"}
            >
              <legend className="fieldset-legend">During sleep</legend>
              <SpeedSelect
                value={draft.duringSleepSpeedLevel}
                options={SLEEP_SPEEDS}
                onChange={(speed) => update("duringSleepSpeedLevel", speed)}
              />
              <MinutesInput
                value={draft.duringSleepMinutes}
                max={MAX_SLEEP_MINUTES}
                onChange={(minutes) => update("duringSleepMinutes", minutes)}
              />
            </fieldset>
            <fieldset
              className="fieldset rounded-field border border-base-300 p-3"
              disabled={save.isPending || draft.sleepPreferenceType === "default"}
            >
              <legend className="fieldset-legend">After waking</legend>
              <label className="label">
                <input
                  type="checkbox"
                  className="toggle toggle-sm"
                  checked={draft.afterWakeUpPowerSwitch === 1}
                  onChange={(event) =>
                    update("afterWakeUpPowerSwitch", event.target.checked ? 1 : 0)
                  }
                />{" "}
                Keep the purifier on
              </label>
              <label className="fieldset">
                <span>Mode</span>
                <select
                  className="select w-full"
                  value={draft.afterWakeUpWorkMode}
                  disabled={draft.afterWakeUpPowerSwitch === 0}
                  onChange={(event) => {
                    const mode = WAKE_MODES.find((option) => option === event.target.value);
                    if (mode != null) update("afterWakeUpWorkMode", mode);
                  }}
                >
                  {WAKE_MODES.map((mode) => (
                    <option key={mode} value={mode}>
                      {MODES[mode].label}
                    </option>
                  ))}
                </select>
              </label>
              <SpeedSelect
                value={draft.afterWakeUpFanSpeedLevel}
                options={SPEEDS}
                disabled={
                  draft.afterWakeUpPowerSwitch === 0 || draft.afterWakeUpWorkMode !== "manual"
                }
                onChange={(speed) => update("afterWakeUpFanSpeedLevel", speed)}
              />
            </fieldset>
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              className="btn btn-outline"
              disabled={save.isPending}
              onClick={() => setChanges(null)}
            >
              Cancel
            </button>
            <button type="submit" className="btn btn-primary" disabled={save.isPending}>
              {save.isPending && <span className="loading loading-xs loading-spinner" />} Save
            </button>
          </div>
        </form>
      )}
    </Section>
  );
}

function SleepSummary({ preference }: { preference: SleepPreference }) {
  const mode = preference.afterWakeUpWorkMode;
  const wake =
    preference.afterWakeUpPowerSwitch === 0
      ? "Standby"
      : mode === "manual"
        ? `Manual · ${speedName(preference.afterWakeUpFanSpeedLevel)}`
        : MODES[mode].label;
  const rows = [
    {
      label: "Sleep profile",
      value: preference.sleepPreferenceType === "custom" ? "Custom" : "Default",
    },
    ...PREPARATION_STEPS.map((step) => ({
      label: step.label,
      value: `${preference[step.flag] === 1 ? "On" : "Off"} · ${speedName(preference[step.speed])} · ${preference[step.minutes]} min`,
    })),
    {
      label: "During sleep",
      value: `${speedName(preference.duringSleepSpeedLevel)} · ${preference.duringSleepMinutes} min`,
    },
    { label: "After waking", value: wake },
  ];
  return (
    <dl className="grid gap-2 sm:grid-cols-2">
      {rows.map(({ label, value }) => (
        <div key={label}>
          <dt className="text-sm text-base-content/70">{label}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  );
}

function speedName(speed: number) {
  return SLEEP_SPEEDS.find(({ value }) => value === speed)?.name ?? String(speed);
}

function SpeedSelect({
  value,
  options,
  onChange,
  disabled,
}: {
  value: number;
  options: readonly { value: number; name: string }[];
  onChange: (value: number) => void;
  disabled?: boolean;
}) {
  return (
    <label className="fieldset">
      <span>Fan speed</span>
      <select
        className="select w-full"
        value={value}
        disabled={disabled}
        onChange={(event) => onChange(Number(event.target.value))}
      >
        {options.map((speed) => (
          <option key={speed.value} value={speed.value}>
            {speed.name}
          </option>
        ))}
      </select>
    </label>
  );
}

function MinutesInput({
  value,
  max,
  onChange,
}: {
  value: number;
  max: number;
  onChange: (value: number) => void;
}) {
  return (
    <label className="fieldset">
      <span>Duration in minutes</span>
      <input
        className="input w-full"
        type="number"
        min={1}
        max={max}
        required
        value={value || ""}
        onChange={(event) => onChange(Number(event.target.value))}
      />
    </label>
  );
}
