import { BsExclamationTriangle, BsInfoCircle } from "react-icons/bs";

import { SETTING_NAMES } from "@/features/purifier/copy";

import type { DeviceState } from "@/features/purifier/api/device-state";

const listFormat = new Intl.ListFormat("en", { type: "conjunction" });

/** A failed status read, and accepted changes that VeSync never reported. */
export function StateNotices({ state }: { state: DeviceState }) {
  return (
    <>
      {state.error != null && (
        <div role="alert" className="alert alert-soft alert-warning">
          <BsExclamationTriangle className="size-5" />
          <span>
            {state.error.message}
            {state.status != null && " The page shows the last status VeSync reported."}
          </span>
        </div>
      )}
      {state.expired != null && (
        <div role="status" className="alert alert-soft alert-info">
          <BsInfoCircle className="size-5" />
          <span>
            VeSync still reports the previous{" "}
            {listFormat.format(state.expired.settings.map((setting) => SETTING_NAMES[setting]))}.
            The purifier may not have applied the change, or changed it again since.
          </span>
        </div>
      )}
    </>
  );
}
