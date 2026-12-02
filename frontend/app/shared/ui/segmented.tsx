import { cn } from "@/shared/utils";

import type { ReactNode } from "react";

type SegmentedOption<T> = { value: T; label: ReactNode };

type SegmentedProps<T> = {
  label: string;
  options: SegmentedOption<T>[];
  /** The selected option, or null when none is. */
  value: T | null;
  /** An option whose change is being sent; it shows a spinner. */
  sending?: T | null;
  disabled?: boolean;
  onChange: (value: T) => void;
};

/** A row of buttons where one is selected, for choosing between a few values. */
export function Segmented<T extends string | number>({
  label,
  options,
  value,
  sending = null,
  disabled = false,
  onChange,
}: SegmentedProps<T>) {
  return (
    <div role="group" aria-label={label} className="join w-full">
      {options.map((option) => (
        <button
          key={option.value}
          type="button"
          aria-pressed={option.value === value}
          disabled={disabled}
          className={cn(
            "btn join-item flex-1 px-2 font-medium",
            option.value === value ? "btn-primary" : "btn-soft",
          )}
          onClick={() => {
            if (option.value !== value) onChange(option.value);
          }}
        >
          {option.value === sending ? (
            <span className="loading loading-xs loading-spinner" />
          ) : (
            option.label
          )}
        </button>
      ))}
    </div>
  );
}
