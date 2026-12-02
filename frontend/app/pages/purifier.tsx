import { useQuery } from "@tanstack/react-query";

import { deviceStateQueryOptions } from "@/features/purifier/api/device-state";
import { useDevice } from "@/features/purifier/device-context";
import { AirQualityCard } from "@/features/purifier/ui/air-quality-card";
import { FanCard } from "@/features/purifier/ui/fan-card";
import { OffTimerCard } from "@/features/purifier/ui/off-timer-card";
import { PanelCard } from "@/features/purifier/ui/panel-card";
import { SchedulesCard } from "@/features/purifier/ui/schedules-card";
import { SleepSettingsCard } from "@/features/purifier/ui/sleep-settings-card";
import { StateNotices } from "@/features/purifier/ui/state-notices";
import { ErrorDetails } from "@/shared/ui/error-details";

export default function PurifierPage() {
  const device = useDevice();
  const state = useQuery(deviceStateQueryOptions(device.id));

  if (state.isPending) {
    return <span className="loading mx-auto mt-16 block loading-md loading-spinner" />;
  }
  if (state.isError) {
    return <ErrorDetails error={state.error} onRetry={() => void state.refetch()} />;
  }

  const { status } = state.data;
  return (
    <div className="flex flex-col gap-4">
      <StateNotices state={state.data} />
      {status == null ? (
        <p className="mt-16 text-center text-base-content/70">Reading the purifier’s status…</p>
      ) : (
        // Filled column by column, so phones keep this order, and cards in a row share a height.
        <div className="grid gap-4 md:grid-flow-col md:grid-cols-2 md:grid-rows-[auto_auto]">
          <AirQualityCard status={status} />
          <FanCard deviceId={device.id} state={state.data} status={status} />
          <PanelCard deviceId={device.id} state={state.data} status={status} />
          <OffTimerCard deviceId={device.id} state={state.data} status={status} />
        </div>
      )}
      {status != null && <SchedulesCard deviceId={device.id} />}
      {status?.sleepPreference != null && (
        <SleepSettingsCard
          deviceId={device.id}
          state={state.data}
          preference={status.sleepPreference}
        />
      )}
    </div>
  );
}
