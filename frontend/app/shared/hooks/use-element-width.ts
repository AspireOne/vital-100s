import { useCallback, useState } from "react";

/** The rendered width of the element given the returned ref, updated as it resizes. */
export function useElementWidth() {
  const [width, setWidth] = useState(0);

  const ref = useCallback((element: HTMLElement | null) => {
    if (element == null) return undefined;
    const observer = new ResizeObserver(([entry]) => {
      if (entry != null) setWidth(entry.contentRect.width);
    });
    observer.observe(element);
    return () => observer.disconnect();
  }, []);

  return [ref, width] as const;
}
