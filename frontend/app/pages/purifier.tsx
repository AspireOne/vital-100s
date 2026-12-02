import { useQuery } from "@tanstack/react-query";

import { deviceStateQueryOptions } from "@/features/purifier/api/device-state";
import { useDevice } from "@/features/purifier/device-context";
import { AirQualityCard } from "@/features/purifier/ui/air-quality-card";
import { FanCard } from "@/features/purifier/ui/fan-card";
import { OffTimerCard } from "@/features/purifier/ui/off-timer-card";
import { PanelCard } from "@/features/purifier/ui/panel-card";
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
        <div className="grid gap-4 md:grid-cols-2 md:items-start">
          <div className="flex flex-col gap-4">
            <AirQualityCard status={status} />
            <FanCard deviceId={device.id} state={state.data} status={status} />
          </div>
          <div className="flex flex-col gap-4">
            <PanelCard deviceId={device.id} state={state.data} status={status} />
            <OffTimerCard deviceId={device.id} state={state.data} status={status} />
          </div>
        </div>
      )}
    </div>
  );
}
