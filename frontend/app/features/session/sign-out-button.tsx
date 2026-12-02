import { BsBoxArrowRight } from "react-icons/bs";

import { useSignOut } from "@/features/session/api";
import { ErrorDetails } from "@/shared/ui/error-details";

/** Ends the VeSync session on the server, for every client, and shows why if that failed. */
export function SignOutButton() {
  const signOut = useSignOut();

  return (
    <>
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
    </>
  );
}
