import { BsInfoCircle } from "react-icons/bs";

import { Tooltip } from "@/shared/ui/tooltip";

import type { ReactNode } from "react";

/** An info icon that explains the thing next to it, on hover, focus or tap. */
export function InfoTip({ label, children }: { label: string; children: ReactNode }) {
  return (
    <Tooltip content={children}>
      <button type="button" className="text-base-content/50" aria-label={`About ${label}`}>
        <BsInfoCircle className="size-3.5" />
      </button>
    </Tooltip>
  );
}
