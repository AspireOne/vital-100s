import type { DeviceState } from "@/features/purifier/api/device-state";

/** VeSync's unmodified status response, including fields the page does not show. */
export function RawStatusCard({ state }: { state: DeviceState }) {
  return (
    <details className="collapse-arrow collapse bg-base-100 card-border">
      <summary className="collapse-title font-semibold">VeSync status response</summary>
      <div className="collapse-content space-y-2">
        <p className="text-sm text-base-content/70">
          As VeSync sent it, without the changes it has not reported yet. Sleep mode settings appear
          only here, under <code>sleepPreference</code>.
        </p>
        <pre className="overflow-x-auto rounded-field bg-base-200 p-3 text-xs">
          {state.raw == null ? "No status read yet." : JSON.stringify(state.raw, null, 2)}
        </pre>
      </div>
    </details>
  );
}
