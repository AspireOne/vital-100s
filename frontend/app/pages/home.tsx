import { useQuery } from "@tanstack/react-query";

import { apiClient, unwrap } from "@/shared/api/client";

export default function Home() {
  const session = useQuery({
    queryKey: ["session"],
    queryFn: ({ signal }) => unwrap(apiClient.GET("/api/session", { signal })),
  });

  return (
    <main className="mx-auto flex max-w-md flex-col gap-3 p-6">
      <h1 className="text-2xl font-semibold">Levoit</h1>
      {session.isPending ? (
        <span className="loading loading-sm loading-spinner" />
      ) : session.isError ? (
        <p className="text-error">{session.error.message}</p>
      ) : (
        <p>Session: {session.data.status}</p>
      )}
    </main>
  );
}
