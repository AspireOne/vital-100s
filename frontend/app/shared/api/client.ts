import createClient from "openapi-fetch";

import { ApiRequestError } from "@/shared/api/errors";

import type { paths } from "@generated/api/schema";

/**
 * Paths are relative to the page's origin: Vite proxies `/api` to the backend in development.
 */
export const apiClient = createClient<paths>();

type Result<T> = { data?: T; error?: unknown; response: Response };

/**
 * Returns the body of a successful response. Throws `ApiRequestError` for an error status
 * and for a request that got no response.
 */
export async function unwrap<T>(request: Promise<Result<T>>): Promise<T> {
  let result: Result<T>;
  try {
    result = await request;
  } catch (error) {
    // fetch rejects with a TypeError when the network fails. Aborts stay as they are.
    if (error instanceof TypeError) throw new ApiRequestError(null, null, { cause: error });
    throw error;
  }
  if (!result.response.ok) throw new ApiRequestError(result.response.status, result.error);
  // openapi-fetch leaves `data` undefined only for responses without a body (204).
  return result.data as T;
}
