import { QueryClientProvider } from "@tanstack/react-query";
import {
  isRouteErrorResponse,
  Links,
  Meta,
  Outlet,
  Scripts,
  ScrollRestoration,
} from "react-router";

import { queryClient } from "@/shared/api/query-client";
import { logger } from "@/shared/logger";

import type { Route } from "./+types/root";
import type { ReactNode } from "react";
import "@fontsource-variable/inter";

import "./app.css";

const log = logger.withContext("Root");

export function meta() {
  return [{ title: "Levoit" }];
}

export function Layout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <head>
        <meta charSet="utf-8" />
        <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover" />
        <Meta />
        <Links />
      </head>
      <body className="min-h-dvh bg-base-200 text-base-content antialiased">
        {children}
        <ScrollRestoration />
        <Scripts />
      </body>
    </html>
  );
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <Outlet />
    </QueryClientProvider>
  );
}

export function HydrateFallback() {
  return <div className="loading m-auto block min-h-dvh loading-md loading-spinner" />;
}

export function ErrorBoundary({ error }: Route.ErrorBoundaryProps) {
  log.error("Unhandled route error", error);
  const message = isRouteErrorResponse(error)
    ? `${error.status} ${error.statusText}`
    : error instanceof Error
      ? error.message
      : "Unknown error";

  return (
    <main className="mx-auto flex min-h-dvh max-w-md flex-col justify-center gap-3 p-6">
      <h1 className="text-xl font-semibold">Something went wrong</h1>
      <p className="text-base-content/70">{message}</p>
    </main>
  );
}
