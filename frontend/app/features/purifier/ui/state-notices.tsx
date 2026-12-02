import { BsExclamationTriangle, BsInfoCircle } from "react-icons/bs";

import { SETTING_NAMES } from "@/features/purifier/copy";

import type { DeviceState } from "@/features/purifier/api/device-state";

const listFormat = new Intl.ListFormat("en", { type: "conjunction" });
const timeFormat = new Intl.DateTimeFormat(undefined, { timeStyle: "medium" });

/** A failed status read, and accepted changes that VeSync never reported. */
export function StateNotices({ state }: { state: DeviceState }) {
  return (
    <>
      {state.error != null && (
        <div role="alert" className="alert items-start alert-soft alert-warning">
          <BsExclamationTriangle className="mt-0.5 size-5" />
          <div className="flex flex-col gap-1">
            <p>The latest status read failed: {state.error.message}</p>
            <p className="font-mono text-xs opacity-80">{state.error.code}</p>
            <p className="text-sm">
              {state.readAt == null
                ? "No status has been read yet."
                : `The page shows the status read at ${timeFormat.format(new Date(state.readAt))}.`}{" "}
              The server tries again with its next read.
            </p>
          </div>
        </div>
      )}
      {state.expired != null && (
        <div role="status" className="alert items-start alert-soft alert-info">
          <BsInfoCircle className="mt-0.5 size-5" />
          <div className="flex flex-col gap-1">
            <p>
              VeSync accepted a change to the{" "}
              {listFormat.format(state.expired.settings.map((setting) => SETTING_NAMES[setting]))},
              but kept reporting the previous value until the server stopped waiting, at{" "}
              {timeFormat.format(new Date(state.expired.at))}. The purifier may not have applied the
              change, or it was changed again since. The page now shows what VeSync reports.
            </p>
            <p className="font-mono text-xs opacity-80">{state.expired.settings.join(", ")}</p>
          </div>
        </div>
      )}
    </>
  );
}
