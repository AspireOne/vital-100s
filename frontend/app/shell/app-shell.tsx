import { NavLink } from "react-router";

import { cn } from "@/shared/utils";

import type { ReactNode } from "react";
import type { IconType } from "react-icons";

export type NavItem = { to: string; label: string; icon: IconType };

type AppShellProps = {
  title: string;
  status: ReactNode;
  nav: NavItem[];
  children: ReactNode;
};

/** Page links sit in the header on wider screens, and in a bottom dock on phones. */
export function AppShell({ title, status, nav, children }: AppShellProps) {
  return (
    <div className="mx-auto flex min-h-dvh w-full max-w-5xl flex-col">
      <header className="sticky top-0 z-10 flex flex-wrap items-center justify-between gap-x-4 bg-base-200/90 px-4 pt-[max(0.75rem,env(safe-area-inset-top))] pb-2 backdrop-blur-sm">
        <h1 className="truncate text-lg font-semibold">{title}</h1>
        <nav className="hidden gap-1 sm:flex">
          {nav.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end
              className={({ isActive }) => cn("btn btn-ghost btn-sm", isActive && "btn-active")}
            >
              <item.icon className="size-4" />
              {item.label}
            </NavLink>
          ))}
        </nav>
        {status}
      </header>
      <main className="flex-1 px-4 pt-2 pb-24 sm:pb-8">{children}</main>
      <nav className="dock border-t border-base-300 bg-base-100 sm:hidden">
        {nav.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end
            className={({ isActive }) => cn(isActive && "dock-active text-primary")}
          >
            <item.icon className="size-5" />
            <span className="dock-label">{item.label}</span>
          </NavLink>
        ))}
      </nav>
    </div>
  );
}
