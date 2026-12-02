import { queryOptions } from "@tanstack/react-query";

import { apiClient, unwrap } from "@/shared/api/client";

export function schedulesQueryOptions(deviceId: string) {
  return queryOptions({
    queryKey: ["devices", deviceId, "schedules"],
    queryFn: ({ signal }) =>
      unwrap(
        apiClient.GET("/api/devices/{deviceId}/schedules", {
          params: { path: { deviceId } },
          signal,
        }),
      ),
  });
}
