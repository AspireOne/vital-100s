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
      {/* Equal outer columns keep the links centered while the status changes width. */}
      <header className="sticky top-0 z-10 grid grid-cols-[minmax(0,1fr)_auto] items-center gap-x-4 bg-base-200/90 px-4 pt-[max(0.75rem,env(safe-area-inset-top))] pb-2 backdrop-blur-sm sm:grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)]">
        <h1 className="truncate text-lg font-semibold">{title}</h1>
        <nav className="hidden gap-2 sm:flex">
          {nav.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end
              // daisyUI styles the link with aria-current, which NavLink sets, as active.
              className={({ isActive }) =>
                cn("btn font-medium", isActive ? "btn-primary" : "btn-ghost")
              }
            >
              <item.icon className="size-5" />
              {item.label}
            </NavLink>
          ))}
        </nav>
        <div className="justify-self-end">{status}</div>
      </header>
      {/* Pages shorter than the screen sit in its middle; longer ones start at the top. */}
      <main className="flex flex-1 flex-col px-4 pt-2 pb-24 sm:pb-8">
        <div className="my-auto">{children}</div>
      </main>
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
