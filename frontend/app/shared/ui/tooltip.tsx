import { Tooltip as RadixTooltip } from "radix-ui";
import { useEffect, useRef, useState, type ReactElement, type ReactNode } from "react";

export const TooltipProvider = RadixTooltip.Provider;

type TooltipProps = {
  content: ReactNode;
  /** One element that accepts a ref. Wrap disabled controls in a span: they get no pointer events. */
  children: ReactElement;
};

/**
 * Shows on hover and keyboard focus, and toggles on tap, which Radix does not do by itself.
 * Adapted from the Optia Vision Trainer frontend.
 */
export function Tooltip({ content, children }: TooltipProps) {
  const [open, setOpen] = useState(false);
  // Whether the tooltip was open when the current touch started; null for other pointers.
  const openAtTouch = useRef<boolean | null>(null);
  const toggleTimer = useRef<number | null>(null);

  useEffect(
    () => () => {
      if (toggleTimer.current != null) window.clearTimeout(toggleTimer.current);
    },
    [],
  );

  return (
    <RadixTooltip.Root open={open} onOpenChange={setOpen} delayDuration={200}>
      <RadixTooltip.Trigger
        asChild
        onPointerDown={(event) => {
          openAtTouch.current = event.pointerType === "touch" ? open : null;
        }}
        onPointerCancel={() => {
          openAtTouch.current = null;
        }}
        onClick={() => {
          const wasOpen = openAtTouch.current;
          openAtTouch.current = null;
          if (wasOpen == null) return;
          // Radix closes the tooltip on every trigger click. Toggle after that handler runs,
          // without preventing the trigger's own click action.
          toggleTimer.current = window.setTimeout(() => {
            setOpen(!wasOpen);
            toggleTimer.current = null;
          }, 0);
        }}
      >
        {children}
      </RadixTooltip.Trigger>
      <RadixTooltip.Portal>
        <RadixTooltip.Content
          sideOffset={8}
          collisionPadding={12}
          className="z-50 max-w-xs rounded-field border border-base-300 bg-base-100 px-3 py-1.5 text-xs leading-snug text-base-content shadow-lg"
        >
          {content}
          <RadixTooltip.Arrow className="fill-base-100" />
        </RadixTooltip.Content>
      </RadixTooltip.Portal>
    </RadixTooltip.Root>
  );
}
