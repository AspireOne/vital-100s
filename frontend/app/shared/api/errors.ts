import type { components } from "@generated/api/schema";

type ApiError = components["schemas"]["ApiError"];
type ValidationError = components["schemas"]["ValidationError"];

/**
 * A failed API request. `status` is null when no response arrived. `apiError` holds the
 * backend's explanation, which is written for display, and `validation` the reasons FastAPI
 * rejected a request body or parameter.
 */
export class ApiRequestError extends Error {
  readonly apiError: ApiError | null;
  readonly validation: ValidationError[];

  constructor(
    readonly status: number | null,
    readonly body: unknown,
    options?: ErrorOptions,
  ) {
    const apiError = isApiError(body) ? body : null;
    super(apiError?.message ?? fallbackMessage(status, body), options);
    this.name = "ApiRequestError";
    this.apiError = apiError;
    this.validation = isValidationError(body) ? (body.detail ?? []) : [];
  }

  /** The technical facts behind the message, such as "HTTP 503 · device_offline". */
  get facts() {
    if (this.status == null) {
      const cause = this.cause instanceof Error ? this.cause.message : null;
      return cause == null ? "No response" : `No response · ${cause}`;
    }
    return this.apiError == null
      ? `HTTP ${this.status}`
      : `HTTP ${this.status} · ${this.apiError.code}`;
  }
}

function fallbackMessage(status: number | null, body: unknown) {
  if (status == null) return "The server could not be reached.";
  if (status === 422) return "The server rejected the request as invalid.";
  // Unexpected failures answer with plain text, such as "Internal Server Error".
  if (typeof body === "string" && body.trim() !== "") return `The server answered: ${body.trim()}`;
  return `The server answered with HTTP ${status}.`;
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

function isValidationError(body: unknown): body is components["schemas"]["HTTPValidationError"] {
  return typeof body === "object" && body != null && "detail" in body && Array.isArray(body.detail);
}

/** One validation failure as text, such as "body → speed: Input should be less than 5". */
export function describeValidation(error: ValidationError) {
  return `${error.loc.join(" → ")}: ${error.msg}`;
}
