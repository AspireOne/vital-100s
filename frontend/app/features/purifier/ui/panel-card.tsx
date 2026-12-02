import { BsInfoCircle } from "react-icons/bs";

import {
  setChildLock,
  setDisplay,
  setLightDetection,
  useDeviceCommand,
} from "@/features/purifier/api/commands";
import {
  CHILD_LOCK_HELP,
  DISPLAY_FOLLOWS_LIGHT_DETECTION,
  DISPLAY_HELP,
  LIGHT_DETECTION_HELP,
} from "@/features/purifier/copy";
import { PendingMark } from "@/features/purifier/ui/pending-mark";
import { Section } from "@/shared/ui/section";
import { Tooltip } from "@/shared/ui/tooltip";
import { cn } from "@/shared/utils";

import type { DeviceState, PurifierStatus, Setting } from "@/features/purifier/api/device-state";
import type { ReactNode } from "react";

type PanelCardProps = { deviceId: string; state: DeviceState; status: PurifierStatus };

/** Settings of the purifier's display and buttons. */
export function PanelCard({ deviceId, state, status }: PanelCardProps) {
  const display = useDeviceCommand(deviceId, "Display change", setDisplay);
  const lightDetection = useDeviceCommand(deviceId, "Light detection change", setLightDetection);
  const childLock = useDeviceCommand(deviceId, "Panel lock change", setChildLock);
  // VeSync rejects display changes while light detection is on.
  const displayLocked = status.lightDetection === true;

  return (
    <Section title="Panel">
      <ul className="flex flex-col divide-y divide-base-300">
        <SwitchRow
          label="Display lights"
          help={DISPLAY_HELP}
          state={state}
          setting="display"
          checked={status.display}
          sending={display.isPending}
          disabledReason={displayLocked ? DISPLAY_FOLLOWS_LIGHT_DETECTION : null}
          onChange={(on) => display.mutate(on)}
        />
        <SwitchRow
          label="Light detection"
          help={LIGHT_DETECTION_HELP}
          state={state}
          setting="lightDetection"
          checked={status.lightDetection}
          sending={lightDetection.isPending}
          onChange={(on) => lightDetection.mutate(on)}
        />
        <SwitchRow
          label="Panel lock"
          help={CHILD_LOCK_HELP}
          state={state}
          setting="childLock"
          checked={status.childLock}
          sending={childLock.isPending}
          onChange={(on) => childLock.mutate(on)}
        />
      </ul>
    </Section>
  );
}

type SwitchRowProps = {
  label: string;
  help: ReactNode;
  state: DeviceState;
  setting: Setting;
  /** Null when VeSync does not report the setting. */
  checked: boolean | null;
  sending: boolean;
  /** Why the switch cannot be used right now, if it cannot. */
  disabledReason?: string | null;
  onChange: (on: boolean) => void;
};

function SwitchRow({
  label,
  help,
  state,
  setting,
  checked,
  sending,
  disabledReason = null,
  onChange,
}: SwitchRowProps) {
  const id = `switch-${setting}`;
  const reasonId = `${id}-reason`;
  const toggle = (
    <input
      id={id}
      type="checkbox"
      // Let the tooltip's trigger receive the pointer instead of the disabled input.
      className={cn("toggle toggle-primary", disabledReason != null && "pointer-events-none")}
      checked={checked ?? false}
      disabled={sending || checked == null || disabledReason != null}
      aria-describedby={disabledReason == null ? undefined : reasonId}
      onChange={(event) => onChange(event.target.checked)}
    />
  );

  return (
    <li className="flex items-center justify-between gap-3 py-3 first:pt-0 last:pb-0">
      <span className="flex items-center gap-2">
        <label htmlFor={id} className="font-medium">
          {label}
        </label>
        <Tooltip content={help}>
          <button type="button" className="text-base-content/50" aria-label={`About ${label}`}>
            <BsInfoCircle className="size-3.5" />
          </button>
        </Tooltip>
        <PendingMark state={state} setting={setting} />
      </span>
      <span className="flex items-center gap-2">
        {sending && <span className="loading loading-xs loading-spinner" />}
        {disabledReason == null ? (
          toggle
        ) : (
          <>
            <span id={reasonId} className="sr-only">
              {disabledReason}
            </span>
            {/* A disabled input gets no pointer events, so the tooltip needs its own trigger. */}
            <Tooltip content={disabledReason}>
              <span className="inline-flex">{toggle}</span>
            </Tooltip>
          </>
        )}
      </span>
    </li>
  );
}
