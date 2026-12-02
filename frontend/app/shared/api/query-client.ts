import { MutationCache, QueryCache, QueryClient } from "@tanstack/react-query";

import { ApiRequestError } from "@/shared/api/errors";
import { logger } from "@/shared/logger";

declare module "@tanstack/react-query" {
  interface Register {
    // Queries and mutations call the API through `unwrap`, which only throws this.
    defaultError: ApiRequestError;
  }
}

/** Shared with the session feature, which owns this query. */
export const SESSION_QUERY_KEY = ["session"] as const;

/** No response, or a status that says nothing about the request itself. */
const TRANSIENT_STATUSES = new Set([null, 502, 503, 504]);

const log = logger.withContext("API");

/** Any request can learn that the session ended; the session query then shows sign-in. */
function onError(error: ApiRequestError) {
  if (error.apiError?.code !== "signed_out") return;
  log.warn("The VeSync session ended");
  void queryClient.invalidateQueries({ queryKey: SESSION_QUERY_KEY });
}

export const queryClient = new QueryClient({
  queryCache: new QueryCache({ onError }),
  mutationCache: new MutationCache({ onError }),
  // Requests go out even when the browser reports no network, so they fail visibly instead
  // of waiting. A paused command would otherwise run on reconnect, perhaps much later.
  defaultOptions: {
    queries: {
      networkMode: "always",
      retry: (failureCount, error) =>
        failureCount === 0 &&
        error instanceof ApiRequestError &&
        TRANSIENT_STATUSES.has(error.status),
    },
    mutations: {
      networkMode: "always",
      // Commands change the purifier; repeating one is the user's decision.
      retry: false,
    },
  },
});
