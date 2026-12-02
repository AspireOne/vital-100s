import { BsPower } from "react-icons/bs";

import {
  setManualSpeed,
  setMode,
  setPower,
  useDeviceCommand,
} from "@/features/purifier/api/commands";
import { LIGHT_DETECTION_SPEED_LIMIT, MODE_ORDER, MODES, SPEEDS } from "@/features/purifier/copy";
import { AutoProfilePicker } from "@/features/purifier/ui/auto-profile-picker";
import { PendingMark } from "@/features/purifier/ui/pending-mark";
import { Section } from "@/shared/ui/section";
import { Segmented } from "@/shared/ui/segmented";
import { cn } from "@/shared/utils";

import type { DeviceState, PurifierStatus } from "@/features/purifier/api/device-state";

type FanCardProps = { deviceId: string; state: DeviceState; status: PurifierStatus };

/** Power, fan mode, manual speed and, in Auto mode, the Auto profile. */
export function FanCard({ deviceId, state, status }: FanCardProps) {
  const power = useDeviceCommand(deviceId, "Power change", setPower);
  const mode = useDeviceCommand(deviceId, "Mode change", setMode);
  const speed = useDeviceCommand(deviceId, "Speed change", setManualSpeed);

  return (
    <Section
      title={
        <>
          Fan <PendingMark state={state} setting="power" />
        </>
      }
      aside={
        <button
          type="button"
          aria-pressed={status.power}
          disabled={power.isPending}
          className={cn("btn rounded-full", status.power ? "btn-primary" : "btn-outline")}
          onClick={() => power.mutate(!status.power)}
        >
          {power.isPending ? (
            <span className="loading loading-xs loading-spinner" />
          ) : (
            <BsPower className="size-4" />
          )}
          {status.power ? "On" : "Standby"}
        </button>
      }
    >
      <fieldset disabled={!status.power} className="flex flex-col gap-4 disabled:opacity-60">
        <div className="flex flex-col gap-2">
          <p className="flex items-center gap-2 text-sm font-medium">
            Mode <PendingMark state={state} setting="mode" />
          </p>
          <Segmented
            label="Mode"
            value={status.mode}
            sending={mode.isPending ? mode.variables : null}
            disabled={mode.isPending}
            options={MODE_ORDER.map((value) => ({ value, label: MODES[value].label }))}
            onChange={(value) => mode.mutate(value)}
          />
          {status.mode != null && (
            <p className="text-sm text-base-content/70">
              {MODES[status.mode].description}
              {status.lightDetection === true &&
                MODES[status.mode].dimmedByLightDetection &&
                ` ${LIGHT_DETECTION_SPEED_LIMIT}`}
            </p>
          )}
        </div>

        <div className="flex flex-col gap-2">
          <p className="flex items-center gap-2 text-sm font-medium">
            Manual speed <PendingMark state={state} setting="manualSpeed" />
          </p>
          <Segmented
            label="Manual speed"
            // Other modes keep the saved speed, but the fan does not run at it.
            value={status.mode === "manual" ? status.manualSpeed : null}
            sending={speed.isPending ? speed.variables : null}
            disabled={speed.isPending}
            options={SPEEDS.map((step) => ({ value: step.value, label: step.value }))}
            onChange={(value) => speed.mutate(value)}
          />
          <p className="text-sm text-base-content/70">
            {status.mode === "manual"
              ? SPEEDS.find((step) => step.value === status.manualSpeed)?.name
              : "Choosing a speed switches to Manual mode."}
          </p>
        </div>

        {status.mode === "auto" && (
          <AutoProfilePicker deviceId={deviceId} state={state} status={status} />
        )}
      </fieldset>
    </Section>
  );
}
