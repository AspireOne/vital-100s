import { useQuery } from "@tanstack/react-query";
import { BsArrowClockwise, BsBoxArrowRight } from "react-icons/bs";

import { healthQueryOptions, sessionQueryOptions, useSignOut } from "@/features/session/api";
import { ErrorDetails } from "@/shared/ui/error-details";
import { Section } from "@/shared/ui/section";
import { cn } from "@/shared/utils";

const timeFormat = new Intl.DateTimeFormat(undefined, { timeStyle: "medium" });

/** The server's health and VeSync session, and signing out, which ends it for every client. */
export function AccountCard() {
  const health = useQuery(healthQueryOptions);
  const session = useQuery(sessionQueryOptions);
  const signOut = useSignOut();
  const devices = session.data?.status === "signed_in" ? session.data.devices.length : null;

  return (
    <Section
      title="Server and account"
      aside={
        <button
          type="button"
          className="btn btn-ghost btn-xs"
          disabled={health.isFetching}
          onClick={() => void health.refetch()}
        >
          <BsArrowClockwise className={cn("size-3.5", health.isFetching && "animate-spin")} />
          Check again
        </button>
      }
    >
      <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1">
        <dt className="text-base-content/70">Server</dt>
        <dd>
          {health.isPending
            ? "checking…"
            : health.isError
              ? health.error.facts
              : `${health.data.status}, checked at ${timeFormat.format(health.dataUpdatedAt)}`}
        </dd>
        <dt className="text-base-content/70">VeSync session</dt>
        <dd>
          {session.data?.status ?? "–"}
          {devices != null && `, ${devices} supported ${devices === 1 ? "purifier" : "purifiers"}`}
        </dd>
      </dl>
      {health.isError && <ErrorDetails error={health.error} />}
      <p className="text-sm text-base-content/70">
        Signing out deletes the saved session on the server, for every device that uses this page.
      </p>
      {signOut.isError && <ErrorDetails error={signOut.error} />}
      <button
        type="button"
        className="btn w-fit btn-outline btn-sm"
        disabled={signOut.isPending}
        onClick={() => signOut.mutate()}
      >
        {signOut.isPending ? (
          <span className="loading loading-xs loading-spinner" />
        ) : (
          <BsBoxArrowRight className="size-4" />
        )}
        Sign out
      </button>
    </Section>
  );
}
