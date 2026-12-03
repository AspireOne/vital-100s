from datetime import UTC, datetime
from pathlib import Path

from pyvesync.models.vesync_models import FirmwareUpdateInfoModel

from levoit.errors import ErrorCode, LevoitError
from levoit.vesync import Change, Device, PurifierCloud, Reading

DEVICE = Device("cid-1", "Bedroom", "LAP-V102S-WEU")
PASSWORD = "correct-password"


# TODO: Mock
def sleep_fields() -> dict[str, int | str]:
    return {
        "sleepPreferenceType": "default",
        "cleaningBeforeBedSwitch": 1,
        "cleaningBeforeBedSpeedLevel": 2,
        "cleaningBeforeBedMinutes": 15,
        "whiteNoiseSleepAidSwitch": 0,
        "whiteNoiseSleepAidSpeedLevel": 1,
        "whiteNoiseSleepAidMinutes": 30,
        "duringSleepSpeedLevel": 5,
        "duringSleepMinutes": 480,
        "afterWakeUpPowerSwitch": 1,
        "afterWakeUpWorkMode": "auto",
        "afterWakeUpFanSpeedLevel": 1,
    }


def status_fields() -> dict:
    return {
        "powerSwitch": 1,
        "workMode": "manual",
        "manualSpeedLevel": 2,
        "fanSpeedLevel": 2,
        "PM25": 6,
        "AQLevel": 1,
        "filterLifePercent": 84,
        "screenSwitch": 1,
        "screenState": 1,
        "childLockSwitch": 0,
        "lightDetectionSwitch": 0,
        "environmentLightState": 1,
        "autoPreference": {"autoPreferenceType": "default", "roomSize": 0},
        "timerRemain": 0,
        "efficientModeTimeRemain": 0,
        "errorCode": 0,
        "scheduleCount": 0,
    }


# TODO: Mock
class FakeCloud(PurifierCloud):
    """VeSync with one purifier whose status changes only when a test edits `fields`.

    Command validation and the fields commands report run unchanged; only requests are faked.
    """

    def __init__(self) -> None:
        super().__init__("UTC")
        self.fields = status_fields()
        self.status_failure: Exception | None = None
        self.command_failure: Exception | None = None
        self.restore_failure: Exception | None = None
        self.sent: list[tuple[str, dict]] = []
        self.schedule_rows = {
            1: {
                "id": 1,
                "enabled": False,
                "type": 0,
                "repeat": 62,
                "tmgEvt": {"clkSec": 3600},
                "startAct": [{"type": "powerSwitch", "num": 0, "act": 0}],
                "delLock": False,
            }
        }
        self.status_reads = 0
        self.signed_in = False

    async def sign_in(self, email: str, password: str, country: str, token_file: Path):
        if password != PASSWORD:
            raise LevoitError(ErrorCode.SIGN_IN_REJECTED, "Rejected.")
        token_file.write_text("{}", encoding="utf-8")
        self.signed_in = True
        return [DEVICE]

    async def restore(self, token_file: Path):
        if self.restore_failure is not None:
            raise self.restore_failure
        if not token_file.exists():
            return None
        self.signed_in = True
        return [DEVICE]

    async def close(self) -> None:
        self.signed_in = False

    async def status(self, device_id: str) -> Reading:
        self.status_reads += 1
        if self.status_failure is not None:
            raise self.status_failure
        return Reading(datetime.now(UTC), dict(self.fields))

    async def _write(self, device_id: str, method: str, data: dict, fields) -> Change:
        if self.command_failure is not None:
            raise self.command_failure
        self.sent.append((method, data))
        return Change(fields)

    async def set_timer(self, device_id: str, hours: int) -> Change:
        return await self._write(
            device_id, "setTimer", {"hours": hours}, {"timerRemain": hours * 3600}
        )

    async def cancel_timer(self, device_id: str) -> Change:
        return await self._write(device_id, "delTimer", {}, {"timerRemain": 0})

    async def schedules(self, device_id: str) -> list[dict]:
        return list(self.schedule_rows.values())

    async def create_schedule(self, device_id: str, data: dict) -> int:
        await self._write(device_id, "addScheduleV3", data, {})
        schedule_id = max(self.schedule_rows, default=0) + 1
        self.schedule_rows[schedule_id] = {**data, "id": schedule_id}
        return schedule_id

    async def update_schedule(self, device_id: str, data: dict) -> int:
        await self._write(device_id, "updScheduleV3", data, {})
        self.schedule_rows[data["id"]] = data
        return data["id"]

    async def delete_schedule(self, device_id: str, schedule_id: int) -> int:
        await self._write(device_id, "delScheduleV3", {"id": schedule_id}, {})
        del self.schedule_rows[schedule_id]
        return schedule_id

    async def history(self, device_id: str, start: int, end: int) -> list[tuple[int, int]]:
        return [(start, 4), (start + 900, 0), (end - 900, 9)]

    async def firmware(self, device_id: str) -> tuple[str | None, list[FirmwareUpdateInfoModel]]:
        return "1.0.0", [
            FirmwareUpdateInfoModel("2.0.0", "2.0.0", "Controller notes", "mcuFw", False),
            FirmwareUpdateInfoModel("1.0.0", "1.0.1", "Main firmware notes", "mainFw", True),
        ]
