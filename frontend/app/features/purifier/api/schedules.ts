import { queryOptions, useMutation, useQueryClient } from "@tanstack/react-query";

import { apiClient, unwrap } from "@/shared/api/client";
import { logger } from "@/shared/logger";
import { showErrorToast } from "@/shared/ui/error-toast";

import type { components } from "@generated/api/schema";

export type Schedule = components["schemas"]["Schedule"];
export type ScheduleCreate = components["schemas"]["ScheduleCreate"];
type SchedulePatch = components["schemas"]["SchedulePatch"];

type ScheduleCommand =
  | { kind: "create"; plan: ScheduleCreate }
  | { kind: "update"; scheduleId: number; patch: SchedulePatch }
  | { kind: "delete"; scheduleId: number };

const log = logger.withContext("API");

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

export function useScheduleCommand(deviceId: string) {
  const client = useQueryClient();
  return useMutation({
    mutationFn: async (command: ScheduleCommand) => {
      log.info(`Schedule ${command.kind}`);
      if (command.kind === "create") {
        return await unwrap(
          apiClient.POST("/api/devices/{deviceId}/schedules", {
            params: { path: { deviceId } },
            body: command.plan,
          }),
        );
      }
      const path = { deviceId, scheduleId: command.scheduleId };
      if (command.kind === "update") {
        return await unwrap(
          apiClient.PATCH("/api/devices/{deviceId}/schedules/{scheduleId}", {
            params: { path },
            body: command.patch,
          }),
        );
      }
      return await unwrap(
        apiClient.DELETE("/api/devices/{deviceId}/schedules/{scheduleId}", {
          params: { path },
        }),
      );
    },
    onSuccess: () =>
      client.invalidateQueries({ queryKey: schedulesQueryOptions(deviceId).queryKey }),
    onError: (error, command) => {
      log.warn(`Schedule ${command.kind} failed`, error);
      showErrorToast(`Schedule ${command.kind} failed`, error);
    },
  });
}
