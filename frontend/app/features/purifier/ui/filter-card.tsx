import { useRef } from "react";

import { resetFilter, useDeviceCommand } from "@/features/purifier/api/commands";
import { PendingMark } from "@/features/purifier/ui/pending-mark";
import { Section } from "@/shared/ui/section";

import type { DeviceState, PurifierStatus } from "@/features/purifier/api/device-state";

type FilterCardProps = { deviceId: string; state: DeviceState; status: PurifierStatus };

/** Filter life, and resetting it after a replacement, which cannot be undone. */
export function FilterCard({ deviceId, state, status }: FilterCardProps) {
  const reset = useDeviceCommand(deviceId, "Filter reset", resetFilter);
  const dialog = useRef<HTMLDialogElement>(null);
  const percent = status.filterLifePercent;

  return (
    <Section
      title={
        <>
          Filter <PendingMark state={state} setting="filterLifePercent" />
        </>
      }
      aside={
        <span className="font-semibold tabular-nums">{percent == null ? "–" : `${percent}%`}</span>
      }
    >
      <progress className="progress progress-primary" value={percent ?? 0} max={100} />
      <p className="text-sm text-base-content/70">Remaining filter life, estimated by VeSync.</p>
      <button
        type="button"
        className="btn w-fit btn-outline btn-sm"
        disabled={reset.isPending}
        onClick={() => dialog.current?.showModal()}
      >
        {reset.isPending && <span className="loading loading-xs loading-spinner" />}
        Reset after replacement…
      </button>

      <dialog ref={dialog} className="modal modal-bottom sm:modal-middle">
        <form method="dialog" className="modal-box">
          <h3 className="text-lg font-semibold">Reset the filter life?</h3>
          <p className="py-3 text-base-content/80">
            Do this only after installing a new filter. Filter life goes back to 100%, and the
            current estimate cannot be restored.
          </p>
          <div className="modal-action flex-wrap">
            <button type="submit" className="btn">
              Keep the current filter life
            </button>
            <button type="submit" className="btn btn-error" onClick={() => reset.mutate()}>
              Reset to 100%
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
