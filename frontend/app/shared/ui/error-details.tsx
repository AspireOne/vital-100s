import { BsExclamationTriangle } from "react-icons/bs";

import { describeValidation, type ApiRequestError } from "@/shared/api/errors";

type ErrorDetailsProps = { error: ApiRequestError; onRetry?: () => void };

/** A failed request with everything known about it: message, status, code and validation. */
export function ErrorDetails({ error, onRetry }: ErrorDetailsProps) {
  return (
    <div role="alert" className="alert items-start alert-soft alert-error">
      <BsExclamationTriangle className="mt-0.5 size-5" />
      <div className="flex flex-col gap-1">
        <p>{error.message}</p>
        <ErrorFacts error={error} />
      </div>
      {onRetry != null && (
        <button type="button" className="btn btn-sm" onClick={onRetry}>
          Try again
        </button>
      )}
    </div>
  );
}

/** The status, code and validation failures, for places that show the message themselves. */
export function ErrorFacts({ error }: { error: ApiRequestError }) {
  return (
    <>
      <p className="font-mono text-xs opacity-80">{error.facts}</p>
      {error.validation.length > 0 && (
        <ul className="list-inside list-disc font-mono text-xs opacity-80">
          {error.validation.map((failure) => (
            <li key={describeValidation(failure)}>{describeValidation(failure)}</li>
          ))}
        </ul>
      )}
    </>
  );
}
