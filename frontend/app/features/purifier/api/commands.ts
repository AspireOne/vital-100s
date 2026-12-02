import { useMutation, useQueryClient } from "@tanstack/react-query";

import { deviceStateQueryOptions, type DeviceState } from "@/features/purifier/api/device-state";
import { apiClient, unwrap } from "@/shared/api/client";
import { logger } from "@/shared/logger";
import { showErrorToast } from "@/shared/ui/error-toast";

import type { components } from "@generated/api/schema";

type FanMode = components["schemas"]["FanMode"];
type AutoPreference = components["schemas"]["AutoPreferenceRequest"];
type SleepPreference = components["schemas"]["SleepPreference"];

const log = logger.withContext("API");

function device(deviceId: string) {
  return { params: { path: { deviceId } } };
}

export const refresh = (deviceId: string) =>
  unwrap(apiClient.POST("/api/devices/{deviceId}/refresh", device(deviceId)));

export const setPower = (deviceId: string, on: boolean) =>
  unwrap(apiClient.PUT("/api/devices/{deviceId}/power", { ...device(deviceId), body: { on } }));

export const setMode = (deviceId: string, mode: FanMode) =>
  unwrap(apiClient.PUT("/api/devices/{deviceId}/mode", { ...device(deviceId), body: { mode } }));

export const setManualSpeed = (deviceId: string, speed: number) =>
  unwrap(
    apiClient.PUT("/api/devices/{deviceId}/manual-speed", { ...device(deviceId), body: { speed } }),
  );

export const setAutoPreference = (deviceId: string, body: AutoPreference) =>
  unwrap(apiClient.PUT("/api/devices/{deviceId}/auto-preference", { ...device(deviceId), body }));

export const setSleepPreference = (deviceId: string, body: SleepPreference) =>
  unwrap(apiClient.PUT("/api/devices/{deviceId}/sleep-preference", { ...device(deviceId), body }));

export const setDisplay = (deviceId: string, on: boolean) =>
  unwrap(apiClient.PUT("/api/devices/{deviceId}/display", { ...device(deviceId), body: { on } }));

export const setLightDetection = (deviceId: string, on: boolean) =>
  unwrap(
    apiClient.PUT("/api/devices/{deviceId}/light-detection", { ...device(deviceId), body: { on } }),
  );

export const setChildLock = (deviceId: string, on: boolean) =>
  unwrap(
    apiClient.PUT("/api/devices/{deviceId}/child-lock", { ...device(deviceId), body: { on } }),
  );

export const startTimer = (deviceId: string, hours: number) =>
  unwrap(apiClient.POST("/api/devices/{deviceId}/timer", { ...device(deviceId), body: { hours } }));

export const cancelTimer = (deviceId: string) =>
  unwrap(apiClient.DELETE("/api/devices/{deviceId}/timer", device(deviceId)));

export const resetFilter = (deviceId: string) =>
  unwrap(apiClient.POST("/api/devices/{deviceId}/filter-reset", device(deviceId)));

/**
 * Sends one kind of command. The returned state replaces the cached one, and a failure is
 * shown as a toast. `action` names the command in logs and messages, such as "Change mode".
 */
export function useDeviceCommand<TVariables = void>(
  deviceId: string,
  action: string,
  send: (deviceId: string, variables: TVariables) => Promise<DeviceState>,
) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (variables: TVariables) => {
      log.info(action, variables);
      return send(deviceId, variables);
    },
    onSuccess: (state) => {
      queryClient.setQueryData(deviceStateQueryOptions(deviceId).queryKey, state);
    },
    onError: (error) => {
      log.warn(`${action} failed`, error);
      showErrorToast(`${action} failed`, error);
    },
  });
}
