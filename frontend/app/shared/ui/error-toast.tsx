import { toast } from "sonner";

import { ErrorFacts } from "@/shared/ui/error-details";

import type { ApiRequestError } from "@/shared/api/errors";

/** A failed action, as a toast with the full error details. */
export function showErrorToast(title: string, error: ApiRequestError) {
  toast.error(title, {
    description: (
      <div className="flex flex-col gap-1">
        <p>{error.message}</p>
        <ErrorFacts error={error} />
      </div>
    ),
    // Long enough to read the details; the close button dismisses it sooner.
    duration: 10_000,
  });
}
