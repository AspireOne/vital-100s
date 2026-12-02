import type { components } from "@generated/api/schema";

type ApiError = components["schemas"]["ApiError"];

/**
 * A failed API request. `status` is null when no response arrived. `apiError` holds the
 * backend's explanation, which is written for display, when it sent one.
 */
export class ApiRequestError extends Error {
  readonly apiError: ApiError | null;

  constructor(
    readonly status: number | null,
    body: unknown,
    options?: ErrorOptions,
  ) {
    const apiError = isApiError(body) ? body : null;
    super(apiError?.message ?? fallbackMessage(status), options);
    this.name = "ApiRequestError";
    this.apiError = apiError;
  }
}

function fallbackMessage(status: number | null) {
  return status == null
    ? "The server could not be reached."
    : `The server answered with HTTP ${status}.`;
}

function isApiError(body: unknown): body is ApiError {
  return (
    typeof body === "object" &&
    body != null &&
    "code" in body &&
    typeof body.code === "string" &&
    "message" in body &&
    typeof body.message === "string"
  );
}
