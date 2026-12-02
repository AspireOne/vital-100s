import { useQuery } from "@tanstack/react-query";
import { BsFan, BsGraphUp, BsInfoCircle } from "react-icons/bs";
import { Outlet } from "react-router";

import { useDeviceEvents } from "@/features/purifier/api/device-state";
import { type Device, type DeviceContext } from "@/features/purifier/device-context";
import { ConnectionStatus } from "@/features/purifier/ui/connection-status";
import { sessionQueryOptions } from "@/features/session/api";
import { SignInPage } from "@/features/session/sign-in-page";
import { SignOutButton } from "@/features/session/sign-out-button";
import { ErrorDetails } from "@/shared/ui/error-details";
import { AppShell, type NavItem } from "@/shell/app-shell";

import type { ReactNode } from "react";

const NAV: NavItem[] = [
  { to: "/", label: "Purifier", icon: BsFan },
  { to: "/history", label: "History", icon: BsGraphUp },
  { to: "/device", label: "Device", icon: BsInfoCircle },
];

/** Shows sign-in until the server has a VeSync session, then the purifier's pages. */
export default function SessionLayout() {
  const session = useQuery(sessionQueryOptions);

  if (session.isPending) return <CenteredMessage busy>Connecting to the server…</CenteredMessage>;
  if (session.isError) {
    return (
      <CenteredMessage>
        <ErrorDetails error={session.error} onRetry={() => void session.refetch()} />
      </CenteredMessage>
    );
  }

  const { data } = session;
  switch (data.status) {
    case "signed_out":
      return <SignInPage />;
    case "connecting":
      return (
        <CenteredMessage busy>
          <p>Resuming the saved VeSync session…</p>
          {data.error != null && (
            <p className="text-sm text-warning">
              The last attempt failed: {data.error.message}{" "}
              <span className="font-mono text-xs">({data.error.code})</span> The server keeps
              trying.
            </p>
          )}
        </CenteredMessage>
      );
    case "signed_in": {
      // The backend lists only supported purifiers; an account rarely has more than one.
      const device = data.devices[0];
      if (device == null) {
        return (
          <CenteredMessage>
            <p>No Vital 100S purifier is registered to this VeSync account.</p>
            <p className="text-sm text-base-content/70">
              The server lists the account’s purifiers when it signs in. To use another account, or
              after adding the purifier in the VeSync app, sign out and sign in again.
            </p>
            <SignOutButton />
          </CenteredMessage>
        );
      }
      return <DeviceLayout device={device} />;
    }
  }
}

function DeviceLayout({ device }: { device: Device }) {
  const events = useDeviceEvents(device.id);
  const context: DeviceContext = { device };

  return (
    <AppShell
      title={device.name}
      status={<ConnectionStatus deviceId={device.id} events={events} />}
      nav={NAV}
    >
      <Outlet context={context} />
    </AppShell>
  );
}

function CenteredMessage({ children, busy = false }: { children: ReactNode; busy?: boolean }) {
  return (
    <main className="flex min-h-dvh flex-col items-center justify-center gap-3 p-6 text-center">
      {busy && <span className="loading loading-md loading-spinner text-primary" />}
      {children}
    </main>
  );
}
