import { queryOptions, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { apiClient, unwrap } from "@/shared/api/client";
import { SESSION_QUERY_KEY } from "@/shared/api/query-client";
import { logger } from "@/shared/logger";

import type { components, paths } from "@generated/api/schema";

export type DeviceState = components["schemas"]["DeviceState"];
export type PurifierStatus = components["schemas"]["PurifierStatus"];
export type Setting = components["schemas"]["Setting"];

const EVENTS_PATH = "/api/devices/{deviceId}/events" satisfies keyof paths;
/** Wait before reopening a stream the server refused, for example while VeSync is down. */
const REOPEN_DELAY_MS = 10_000;
/**
 * While watched, the server reads the status every minute and sends an event after each
 * read, even a failed one. A longer silence means the connection died without an error,
 * as it can when a phone sleeps, so the stream is reopened.
 */
const SILENCE_LIMIT_MS = 3 * 60_000;
const SILENCE_CHECK_MS = 15_000;

const log = logger.withContext("Events");

export function deviceStateQueryOptions(deviceId: string) {
  return queryOptions({
    queryKey: ["devices", deviceId, "state"],
    queryFn: ({ signal }) =>
      unwrap(apiClient.GET("/api/devices/{deviceId}", { params: { path: { deviceId } }, signal })),
    // The event stream keeps the cached state current.
    staleTime: Infinity,
  });
}

/**
 * - `connecting`: opening the stream.
 * - `live`: open; events arrive when the state changes.
 * - `retrying`: the connection dropped and the browser is reopening it.
 * - `refused`: the server refused the stream; a new one opens after a delay.
 */
export type StreamStatus = "connecting" | "live" | "retrying" | "refused";

export type DeviceEvents = {
  status: StreamStatus;
  /** When the stream status last changed, in milliseconds since the epoch. */
  statusSince: number;
  /** When the latest event arrived, or null before the first. */
  lastEventAt: number | null;
};

/**
 * Keeps the device's cached state current from the server's event stream, which also makes
 * the server poll VeSync while the page is open.
 */
export function useDeviceEvents(deviceId: string): DeviceEvents {
  const queryClient = useQueryClient();
  const [stream, setStream] = useState(() => ({
    status: "connecting" as StreamStatus,
    since: Date.now(),
  }));
  const [lastEventAt, setLastEventAt] = useState<number | null>(null);
  // Bumped to open a new stream after the browser gave up on the previous one.
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const url = EVENTS_PATH.replace("{deviceId}", encodeURIComponent(deviceId));
    const source = new EventSource(url);
    let reopenTimer: number | undefined;
    let lastHeard = Date.now();
    const enter = (status: StreamStatus) => setStream({ status, since: Date.now() });
    const reopen = () => setAttempt((value) => value + 1);
    const watchdog = window.setInterval(() => {
      if (Date.now() - lastHeard < SILENCE_LIMIT_MS) return;
      log.warn("No events for too long; reopening the stream");
      reopen();
    }, SILENCE_CHECK_MS);

    source.onopen = () => {
      log.info("Stream open");
      enter("live");
    };
    source.onmessage = (event: MessageEvent<string>) => {
      // The API contract: every event's data is a JSON DeviceState.
      const state = JSON.parse(event.data) as DeviceState;
      queryClient.setQueryData(deviceStateQueryOptions(deviceId).queryKey, state);
      lastHeard = Date.now();
      setLastEventAt(lastHeard);
    };
    source.onerror = () => {
      if (source.readyState !== EventSource.CLOSED) {
        log.warn("Stream dropped; the browser reopens it");
        enter("retrying");
        return;
      }
      // The server refused the stream, for example because the session ended.
      log.warn("Stream refused; checking the session");
      enter("refused");
      void queryClient.invalidateQueries({ queryKey: SESSION_QUERY_KEY });
      window.clearInterval(watchdog);
      reopenTimer = window.setTimeout(reopen, REOPEN_DELAY_MS);
    };

    return () => {
      window.clearInterval(watchdog);
      window.clearTimeout(reopenTimer);
      source.close();
    };
  }, [deviceId, queryClient, attempt]);

  return { status: stream.status, statusSince: stream.since, lastEventAt };
}

/** Seconds the stream waits before reopening after the server refused it. */
export const REOPEN_DELAY_SECONDS = REOPEN_DELAY_MS / 1000;

/** When VeSync accepted a change to this setting that its status does not show yet. */
export function pendingSince(state: DeviceState, setting: Setting) {
  return state.pending.find((pending) => pending.setting === setting)?.acceptedAt ?? null;
}
