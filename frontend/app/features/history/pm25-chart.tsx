import { useState, type PointerEvent } from "react";

import {
  nearest,
  timeTicks,
  toRuns,
  valueTicks,
  type Point,
} from "@/features/history/chart-geometry";
import { useElementWidth } from "@/shared/hooks/use-element-width";

import type { AirQualityHistory } from "@/features/history/api";

const HEIGHT = 240;
const MARGIN = { top: 12, right: 12, bottom: 28, left: 34 };
/** Narrowest room a time-axis label needs. */
const TICK_SPACING_PX = 60;
const VALUE_TICK_COUNT = 4;
/** WHO's 24-hour PM2.5 guideline, drawn as a reference when the scale reaches it. */
const WHO_DAILY_GUIDELINE = 15;
const TOOLTIP_WIDTH_PX = 168;

const hourFormat = new Intl.DateTimeFormat(undefined, { hour: "2-digit", minute: "2-digit" });
const dayFormat = new Intl.DateTimeFormat(undefined, { month: "short", day: "numeric" });
const fullFormat = new Intl.DateTimeFormat(undefined, {
  weekday: "short",
  day: "numeric",
  month: "short",
  hour: "2-digit",
  minute: "2-digit",
});

/**
 * PM2.5 over time. The line breaks where readings are missing; hovering or dragging shows
 * the nearest reading.
 */
export function Pm25Chart({ history }: { history: AirQualityHistory }) {
  const [containerRef, width] = useElementWidth();
  const [hovered, setHovered] = useState<Point | null>(null);

  const runs = toRuns(history.samples, history.intervalSeconds);
  const points = runs.flat();
  const start = new Date(history.start).getTime();
  const end = new Date(history.end).getTime();
  const maxValue = Math.max(0, ...points.map((point) => point.pm25));
  const yTicks = valueTicks(maxValue, VALUE_TICK_COUNT);
  const yMax = yTicks[yTicks.length - 1] ?? 1;
  const plotWidth = Math.max(width - MARGIN.left - MARGIN.right, 0);
  const plotHeight = HEIGHT - MARGIN.top - MARGIN.bottom;
  const { ticks: xTicks, daily } = timeTicks(start, end, Math.floor(plotWidth / TICK_SPACING_PX));

  const x = (time: number) => MARGIN.left + ((time - start) / (end - start)) * plotWidth;
  const y = (value: number) => MARGIN.top + plotHeight - (value / yMax) * plotHeight;
  const line = (run: Point[]) =>
    run
      .map((point, index) => `${index === 0 ? "M" : "L"}${x(point.time)},${y(point.pm25)}`)
      .join("");
  const baseline = y(0);
  const pointAt = (event: PointerEvent<SVGSVGElement>) => {
    const bounds = event.currentTarget.getBoundingClientRect();
    const time = start + ((event.clientX - bounds.left - MARGIN.left) / plotWidth) * (end - start);
    return nearest(points, time);
  };

  return (
    <div ref={containerRef} className="relative w-full">
      {width > 0 && (
        <svg
          width={width}
          height={HEIGHT}
          role="img"
          aria-label={`PM2.5 from ${fullFormat.format(start)} to ${fullFormat.format(end)}. The table below lists every reading.`}
          className="touch-pan-y select-none"
          // A tap fires no move, so a press also picks the nearest reading.
          onPointerDown={(event) => setHovered(pointAt(event))}
          onPointerMove={(event) => setHovered(pointAt(event))}
          onPointerLeave={(event) => {
            // Touch leaves when the finger lifts; keep the tapped reading shown.
            if (event.pointerType !== "touch") setHovered(null);
          }}
        >
          {yTicks.map((tick) => (
            <g key={tick}>
              <line
                x1={MARGIN.left}
                x2={MARGIN.left + plotWidth}
                y1={y(tick)}
                y2={y(tick)}
                className="stroke-base-300"
                strokeWidth={1}
              />
              <text
                x={MARGIN.left - 6}
                y={y(tick)}
                textAnchor="end"
                dominantBaseline="middle"
                className="fill-base-content/60 text-[11px] tabular-nums"
              >
                {tick}
              </text>
            </g>
          ))}
          {xTicks.map((tick) => (
            <text
              key={tick}
              x={x(tick)}
              y={HEIGHT - 8}
              textAnchor="middle"
              className="fill-base-content/60 text-[11px]"
            >
              {(daily ? dayFormat : hourFormat).format(tick)}
            </text>
          ))}
          {WHO_DAILY_GUIDELINE <= yMax && (
            <g>
              <line
                x1={MARGIN.left}
                x2={MARGIN.left + plotWidth}
                y1={y(WHO_DAILY_GUIDELINE)}
                y2={y(WHO_DAILY_GUIDELINE)}
                className="stroke-base-content/45"
                strokeWidth={1}
              />
              <text
                x={MARGIN.left + plotWidth}
                y={y(WHO_DAILY_GUIDELINE) - 5}
                textAnchor="end"
                // A halo in the card color keeps the label legible where it crosses the line.
                className="fill-base-content/70 stroke-base-100 text-[11px] [paint-order:stroke]"
                strokeWidth={4}
                strokeLinejoin="round"
              >
                WHO 24-hour guideline
              </text>
            </g>
          )}
          {runs.map((run) => (
            <g key={run[0]?.time}>
              <path
                d={`${line(run)}L${x(run[run.length - 1]?.time ?? start)},${baseline}L${x(run[0]?.time ?? start)},${baseline}Z`}
                className="fill-(--chart-pm25)"
                fillOpacity={0.1}
              />
              {run.length === 1 ? (
                <circle
                  cx={x(run[0]?.time ?? start)}
                  cy={y(run[0]?.pm25 ?? 0)}
                  r={2}
                  className="fill-(--chart-pm25)"
                />
              ) : (
                <path
                  d={line(run)}
                  fill="none"
                  className="stroke-(--chart-pm25)"
                  strokeWidth={2}
                  strokeLinejoin="round"
                  strokeLinecap="round"
                />
              )}
            </g>
          ))}
          {hovered != null && (
            <g pointerEvents="none">
              <line
                x1={x(hovered.time)}
                x2={x(hovered.time)}
                y1={MARGIN.top}
                y2={baseline}
                className="stroke-base-content/40"
                strokeWidth={1}
              />
              <circle
                cx={x(hovered.time)}
                cy={y(hovered.pm25)}
                r={5}
                className="fill-(--chart-pm25) stroke-base-100"
                strokeWidth={2}
              />
            </g>
          )}
          {/* Captures the pointer across the whole plot, not only on the line. */}
          <rect
            x={MARGIN.left}
            y={MARGIN.top}
            width={plotWidth}
            height={plotHeight}
            fill="transparent"
          />
        </svg>
      )}
      {hovered != null && (
        <div
          role="status"
          className="pointer-events-none absolute top-0 rounded-field border border-base-300 bg-base-100 px-3 py-1.5 text-xs shadow-lg"
          style={{
            width: TOOLTIP_WIDTH_PX,
            left: Math.min(
              Math.max(x(hovered.time) - TOOLTIP_WIDTH_PX / 2, 0),
              width - TOOLTIP_WIDTH_PX,
            ),
          }}
        >
          <p className="text-base-content/70">{fullFormat.format(hovered.time)}</p>
          <p className="font-semibold tabular-nums">{hovered.pm25} µg/m³</p>
        </div>
      )}
    </div>
  );
}
