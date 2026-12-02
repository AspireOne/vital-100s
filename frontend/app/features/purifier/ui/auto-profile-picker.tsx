import { useState } from "react";

import { setAutoPreference, useDeviceCommand } from "@/features/purifier/api/commands";
import { AUTO_PROFILE_ORDER, AUTO_PROFILES } from "@/features/purifier/copy";
import { PendingMark } from "@/features/purifier/ui/pending-mark";
import { formText } from "@/shared/form";
import { Segmented } from "@/shared/ui/segmented";

import type { DeviceState, PurifierStatus } from "@/features/purifier/api/device-state";
import type { components } from "@generated/api/schema";

type AutoProfile = components["schemas"]["AutoProfile"];

/** VeSync takes square feet; the page shows square metres. */
const SQFT_PER_SQM = 10.763_910_4;

const toSqm = (sqft: number) => Math.round(sqft / SQFT_PER_SQM);
const toSqft = (sqm: number) => Math.round(sqm * SQFT_PER_SQM);

type AutoProfilePickerProps = { deviceId: string; state: DeviceState; status: PurifierStatus };

/** Default and Quiet apply at once. Efficient needs the room size first. */
export function AutoProfilePicker({ deviceId, state, status }: AutoProfilePickerProps) {
  const preference = useDeviceCommand(deviceId, "Auto profile change", setAutoPreference);
  // Efficient is chosen locally until its room size is applied.
  const [choosingEfficient, setChoosingEfficient] = useState(false);
  const shown: AutoProfile | null = choosingEfficient ? "efficient" : status.autoProfile;
  const storedSqm = status.roomSizeSqft == null ? null : toSqm(status.roomSizeSqft);

  return (
    <div className="flex flex-col gap-2">
      <p className="flex items-center gap-2 text-sm font-medium">
        Auto profile <PendingMark state={state} setting="autoProfile" />
      </p>
      <Segmented
        label="Auto profile"
        value={shown}
        sending={preference.isPending ? preference.variables.profile : null}
        disabled={preference.isPending}
        options={AUTO_PROFILE_ORDER.map((value) => ({ value, label: AUTO_PROFILES[value].label }))}
        onChange={(profile) => {
          if (profile === "efficient") {
            setChoosingEfficient(true);
          } else {
            setChoosingEfficient(false);
            preference.mutate({ profile });
          }
        }}
      />
      {shown != null && (
        <p className="text-sm text-base-content/70">{AUTO_PROFILES[shown].description}</p>
      )}
      {shown === "efficient" && (
        <form
          className="flex items-end gap-2"
          onSubmit={(event) => {
            event.preventDefault();
            const sqm = Number(formText(event.currentTarget, "roomSize"));
            preference.mutate(
              { profile: "efficient", roomSizeSqft: toSqft(sqm) },
              { onSuccess: () => setChoosingEfficient(false) },
            );
          }}
        >
          <label className="floating-label flex-1">
            <span>Room size</span>
            <div className="input w-full">
              <input
                name="roomSize"
                type="number"
                inputMode="numeric"
                min={1}
                required
                placeholder="Room size"
                // Remount when VeSync reports another size, so the field shows it.
                key={storedSqm}
                defaultValue={storedSqm ?? undefined}
              />
              <span className="text-base-content/60">m²</span>
            </div>
          </label>
          <button type="submit" className="btn btn-primary" disabled={preference.isPending}>
            Apply
          </button>
        </form>
      )}
    </div>
  );
}
