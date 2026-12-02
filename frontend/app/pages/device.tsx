import { useQuery } from "@tanstack/react-query";

import { deviceStateQueryOptions } from "@/features/purifier/api/device-state";
import { useDevice } from "@/features/purifier/device-context";
import { FilterCard } from "@/features/purifier/ui/filter-card";
import { FirmwareCard } from "@/features/purifier/ui/firmware-card";
import { RawStatusCard } from "@/features/purifier/ui/raw-status-card";
import { ReportedDataCard } from "@/features/purifier/ui/reported-data-card";
import { AccountCard } from "@/features/session/account-card";
import { ErrorDetails } from "@/shared/ui/error-details";

export default function DevicePage() {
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
    <div className="grid gap-4 md:grid-cols-2 md:items-start">
      <div className="flex flex-col gap-4">
        {status != null && <FilterCard deviceId={device.id} state={state.data} status={status} />}
        <FirmwareCard deviceId={device.id} />
        <AccountCard />
      </div>
      <div className="flex flex-col gap-4">
        <ReportedDataCard state={state.data} />
        <RawStatusCard state={state.data} />
      </div>
    </div>
  );
}
