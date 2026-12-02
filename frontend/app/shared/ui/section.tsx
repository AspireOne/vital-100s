import { cn } from "@/shared/utils";

import type { ReactNode } from "react";

type SectionProps = {
  title: ReactNode;
  /** Shown at the end of the title row, such as a status or an action. */
  aside?: ReactNode;
  className?: string;
  children: ReactNode;
};

/** A titled card: the page's unit of grouping. */
export function Section({ title, aside, className, children }: SectionProps) {
  return (
    <section className={cn("card bg-base-100 card-border", className)}>
      <div className="card-body gap-4 p-4 sm:p-5">
        <div className="flex min-h-6 items-center justify-between gap-3">
          <h2 className="card-title text-base">{title}</h2>
          {aside}
        </div>
        {children}
      </div>
    </section>
  );
}
