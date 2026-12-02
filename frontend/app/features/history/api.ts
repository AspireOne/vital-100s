import { keepPreviousData, queryOptions } from "@tanstack/react-query";

import { apiClient, unwrap } from "@/shared/api/client";

import type { components } from "@generated/api/schema";

export type AirQualityHistory = components["schemas"]["AirQualityHistory"];
export type Pm25Sample = components["schemas"]["Pm25Sample"];

/** VeSync adds a reading every 15 minutes, and history ends at the last full hour. */
const STALE_MS = 5 * 60_000;
/** Picks up a new hour while the page stays open. */
const REFETCH_MS = 15 * 60_000;

export function historyQueryOptions(deviceId: string, hours: number) {
  return queryOptions({
    queryKey: ["devices", deviceId, "history", hours],
    queryFn: ({ signal }) =>
      unwrap(
        apiClient.GET("/api/devices/{deviceId}/history", {
          params: { path: { deviceId }, query: { hours } },
          signal,
        }),
      ),
    staleTime: STALE_MS,
    refetchInterval: REFETCH_MS,
    // Keep the previous range on screen while another one loads.
    placeholderData: keepPreviousData,
  });
}
