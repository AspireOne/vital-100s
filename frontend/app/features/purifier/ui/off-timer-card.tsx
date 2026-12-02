import { cancelTimer, startTimer, useDeviceCommand } from "@/features/purifier/api/commands";
import { remainingSeconds } from "@/features/purifier/readings";
import { PendingMark } from "@/features/purifier/ui/pending-mark";
import { formText } from "@/shared/form";
import { formatDuration } from "@/shared/format";
import { useNow } from "@/shared/hooks/use-now";
import { Section } from "@/shared/ui/section";

import type { DeviceState, PurifierStatus } from "@/features/purifier/api/device-state";

/** The backend accepts whole hours from 1 to 24. */
const TIMER_HOURS = Array.from({ length: 24 }, (_, index) => index + 1);
const DEFAULT_TIMER_HOURS = 2;

type OffTimerCardProps = { deviceId: string; state: DeviceState; status: PurifierStatus };

/** Counts down a running off timer, or starts one. */
export function OffTimerCard({ deviceId, state, status }: OffTimerCardProps) {
  const start = useDeviceCommand(deviceId, "Timer start", startTimer);
  const cancel = useDeviceCommand(deviceId, "Timer cancel", cancelTimer);
  const timer = status.timer;
  const running = timer != null && timer.remainingSeconds > 0;
  const now = useNow(1000, running);
  const remaining = running ? remainingSeconds(timer, now) : 0;

  return (
    <Section
      title={
        <>
          Off timer <PendingMark state={state} setting="timer" />
        </>
      }
    >
      {running ? (
        <div className="flex items-center justify-between gap-3">
          <p>
            <span className="block text-sm text-base-content/70">Standby in</span>
            <span className="text-2xl font-semibold tabular-nums">{formatDuration(remaining)}</span>
          </p>
          <button
            type="button"
            className="btn btn-outline"
            disabled={cancel.isPending}
            onClick={() => cancel.mutate()}
          >
            {cancel.isPending && <span className="loading loading-xs loading-spinner" />}
            Cancel timer
          </button>
        </div>
      ) : (
        <form
          className="flex items-center gap-2"
          onSubmit={(event) => {
            event.preventDefault();
            start.mutate(Number(formText(event.currentTarget, "hours")));
          }}
        >
          <select
            name="hours"
            aria-label="Timer length"
            className="select flex-1"
            defaultValue={DEFAULT_TIMER_HOURS}
            disabled={!status.power}
          >
            {TIMER_HOURS.map((hours) => (
              <option key={hours} value={hours}>
                {hours === 1 ? "1 hour" : `${hours} hours`}
              </option>
            ))}
          </select>
          <button
            type="submit"
            className="btn btn-primary"
            disabled={!status.power || start.isPending}
          >
            {start.isPending && <span className="loading loading-xs loading-spinner" />}
            Start
          </button>
        </form>
      )}
      <p className="text-sm text-base-content/70">
        {!status.power
          ? "Turn the purifier on to start a timer."
          : running && remaining <= 0
            ? "The timer has run out. The next status read shows whether the purifier went to standby."
            : "The purifier goes to standby when the timer ends."}
      </p>
    </Section>
  );
}
