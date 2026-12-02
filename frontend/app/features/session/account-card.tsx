import { BsBoxArrowRight } from "react-icons/bs";

import { useSignOut } from "@/features/session/api";
import { Section } from "@/shared/ui/section";

/** Signing out of VeSync on the server, which ends it for every client. */
export function AccountCard() {
  const signOut = useSignOut();

  return (
    <Section title="VeSync account">
      <p className="text-sm text-base-content/70">
        Signing out deletes the saved session on the server, for every device that uses this page.
      </p>
      {signOut.isError && <p className="text-sm text-error">{signOut.error.message}</p>}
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
