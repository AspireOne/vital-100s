import { useOutletContext } from "react-router";

import type { components } from "@generated/api/schema";

export type Device = components["schemas"]["Device"];

/** What the signed-in layout passes to the pages it renders. */
export type DeviceContext = { device: Device };

export function useDevice() {
  return useOutletContext<DeviceContext>().device;
}
