import { QueryClient } from "@tanstack/react-query";

import { ApiRequestError } from "@/shared/api/errors";

declare module "@tanstack/react-query" {
  interface Register {
    // Queries and mutations call the API through `unwrap`, which only throws this.
    defaultError: ApiRequestError;
  }
}

/** No response, or a status that says nothing about the request itself. */
const TRANSIENT_STATUSES = new Set([null, 502, 503, 504]);

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: (failureCount, error) =>
        failureCount === 0 &&
        error instanceof ApiRequestError &&
        TRANSIENT_STATUSES.has(error.status),
    },
    mutations: {
      // Commands change the purifier; repeating one is the user's decision.
      retry: false,
    },
  },
});
