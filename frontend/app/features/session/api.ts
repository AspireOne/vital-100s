import { queryOptions, useMutation, useQueryClient } from "@tanstack/react-query";

import { apiClient, unwrap } from "@/shared/api/client";
import { SESSION_QUERY_KEY } from "@/shared/api/query-client";
import { logger } from "@/shared/logger";

import type { components } from "@generated/api/schema";

type Session = components["schemas"]["Session"];
type SignInRequest = components["schemas"]["SignInRequest"];

/** How often to ask whether the server finished resuming its saved session. */
const CONNECTING_POLL_MS = 2000;

const log = logger.withContext("Session");

export const sessionQueryOptions = queryOptions({
  queryKey: SESSION_QUERY_KEY,
  queryFn: ({ signal }) => unwrap(apiClient.GET("/api/session", { signal })),
  refetchInterval: (query) =>
    query.state.data?.status === "connecting" ? CONNECTING_POLL_MS : false,
});

export function useSignIn() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: SignInRequest) => unwrap(apiClient.POST("/api/session", { body })),
    onSuccess: (session) => {
      log.info("Signed in");
      queryClient.setQueryData<Session>(SESSION_QUERY_KEY, session);
    },
  });
}

export function useSignOut() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => unwrap(apiClient.DELETE("/api/session")),
    onSuccess: () => {
      log.info("Signed out");
      queryClient.removeQueries({
        predicate: (query) => query.queryKey[0] !== SESSION_QUERY_KEY[0],
      });
      queryClient.setQueryData<Session>(SESSION_QUERY_KEY, { status: "signed_out" });
    },
  });
}

export const healthQueryOptions = queryOptions({
  queryKey: ["health"],
  queryFn: ({ signal }) => unwrap(apiClient.GET("/api/health", { signal })),
});
