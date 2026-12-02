import { queryOptions } from "@tanstack/react-query";

import { apiClient, unwrap } from "@/shared/api/client";

export function firmwareQueryOptions(deviceId: string) {
  return queryOptions({
    queryKey: ["devices", deviceId, "firmware"],
    queryFn: ({ signal }) =>
      unwrap(
        apiClient.GET("/api/devices/{deviceId}/firmware", {
          params: { path: { deviceId } },
          signal,
        }),
      ),
  });
}
