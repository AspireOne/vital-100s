"""VeSync session and the Vital 100S cloud contract."""

import asyncio
import logging
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path

from pyvesync import VeSync
from pyvesync.const import ConnectionStatus
from pyvesync.devices.vesyncpurifier import VeSyncAirBaseV2
from pyvesync.models.vesync_models import (
    FirmwareUpdateInfoModel,
    RequestFirmwareModel,
    ResponseFirmwareModel,
)
from pyvesync.utils.errors import VeSyncLoginError
from pyvesync.utils.helpers import Helpers

from .errors import ErrorCode, LevoitError

LOGGER = logging.getLogger(__name__)
MODEL_PREFIX = "LAP-V102S"
FAN_SPEEDS = (1, 2, 3, 4)
# setAutoPreference carries a room size, as pyvesync sends it, even for profiles that ignore it.
IGNORED_ROOM_SIZE_SQFT = 600
MAX_TIMER_HOURS = 24
SECONDS_PER_HOUR = 3600
HISTORY_SAMPLE_SECONDS = 15 * 60
HISTORY_REQUEST_SECONDS = 7 * 24 * SECONDS_PER_HOUR
HISTORY_METHOD = "getHistoricalAirQualityData"
HISTORY_ENDPOINT = f"/cloud/v2/deviceManaged/{HISTORY_METHOD}"
FIRMWARE_ENDPOINT = "/cloud/v2/deviceManaged/getFirmwareUpdateInfoList"
DEVICE_OFFLINE_CODE = -11300030
# Also returned for setDisplay while light detection controls the panel.
NOT_SUPPORTED_CODE = "11017000"
TOKEN_FILE_MODE = 0o600


class FanMode(StrEnum):
    """`workMode` values, also the API's names for the modes."""

    MANUAL = "manual"
    AUTO = "auto"
    SLEEP = "sleep"
    PET = "pet"


class AutoProfile(StrEnum):
    """`autoPreferenceType` values, also the API's names for the profiles."""

    DEFAULT = "default"
    QUIET = "quiet"
    EFFICIENT = "efficient"


def rejected(message: str) -> LevoitError:
    return LevoitError(ErrorCode.VESYNC_REJECTED, message)


class RejectedRequest(LevoitError):
    """VeSync answered a device request with an error code."""

    def __init__(self, vesync_code: str) -> None:
        detail = f" ({vesync_code})" if vesync_code.lstrip("-").isdecimal() else ""
        super().__init__(ErrorCode.VESYNC_REJECTED, f"VeSync rejected the request{detail}.")
        self.vesync_code = vesync_code


@dataclass(frozen=True)
class Device:
    id: str
    name: str
    model: str


@dataclass(frozen=True)
class Reading:
    """One purifier status response, as VeSync returned its fields."""

    at: datetime
    fields: dict

    def number(self, name: str) -> int | None:
        value = self.fields.get(name)
        return value if type(value) is int else None

    def switch(self, name: str) -> bool | None:
        value = self.number(name)
        return bool(value) if value in (0, 1) else None

    @property
    def mode(self) -> str | None:
        value = self.fields.get("workMode")
        mode = value.casefold() if isinstance(value, str) else None
        return mode if mode in FanMode else None

    @property
    def auto_preferences(self) -> dict:
        value = self.fields.get("autoPreference")
        return value if isinstance(value, dict) else {}


@dataclass(frozen=True)
class Change:
    """Status fields that an accepted command set, keyed by status field name.

    Fields nested in a preference object use a dotted name.
    """

    fields: dict[str, int | str]


def bypass_result(response: dict | None) -> object:
    envelope = response
    for _ in range(2):
        if not isinstance(envelope, dict) or type(envelope.get("code")) not in (int, str):
            raise rejected("VeSync returned an incomplete response.")
        code = str(envelope["code"])
        if code == str(DEVICE_OFFLINE_CODE):
            raise LevoitError(ErrorCode.DEVICE_OFFLINE, "VeSync says the purifier is offline.")
        if code != "0":
            raise RejectedRequest(code)
        envelope = envelope.get("result")
    return envelope


class PurifierCloud:
    """One VeSync account session and its Vital 100S purifiers."""

    def __init__(self, time_zone: str) -> None:
        self.time_zone = time_zone
        self.client: VeSync | None = None
        self.devices: dict[str, VeSyncAirBaseV2] = {}

    async def sign_in(
        self,
        email: str,
        password: str,
        country: str,
        token_file: Path,
    ) -> list[Device]:
        """Sign in with the account password and save the session token.

        The password stays in memory so pyvesync can renew the token until restart.
        """
        await self.close()
        LOGGER.info("Signing into VeSync")
        client = self._open(email, password, country)
        try:
            try:
                signed_in = await client.login()
            except VeSyncLoginError as error:
                LOGGER.warning("VeSync rejected sign-in (%s)", type(error).__name__)
                signed_in = False
            if not signed_in:
                raise LevoitError(
                    ErrorCode.SIGN_IN_REJECTED,
                    "VeSync rejected sign-in. Check the email, password, and account country.",
                )
            await client.save_credentials(token_file)
            await asyncio.to_thread(token_file.chmod, TOKEN_FILE_MODE)
            # Loading the file makes pyvesync save renewed tokens back into it.
            await client.load_credentials_from_file(token_file)
            return await self._load_devices()
        except BaseException:
            await self.close()
            raise

    async def restore(self, token_file: Path) -> list[Device] | None:
        """Resume a saved session, or return None when no session is saved."""
        await self.close()
        # Without a password, a rejected token ends the session instead of renewing it.
        client = self._open("", "", "")
        try:
            if not await client.load_credentials_from_file(token_file):
                await self.close()
                return None
            LOGGER.info("Restoring the saved VeSync session")
            return await self._load_devices()
        except BaseException:
            await self.close()
            raise

    def _open(self, email: str, password: str, country: str) -> VeSync:
        self.client = VeSync(
            username=email,
            password=password,
            country_code=country,
            time_zone=self.time_zone,
            redact=True,
        )
        return self.client

    async def _load_devices(self) -> list[Device]:
        client = self._client()
        if not await client.get_devices():
            raise rejected("Signed in, but VeSync could not load your devices.")
        self.devices = {
            device.cid: device
            for device in client.devices.air_purifiers
            if isinstance(device, VeSyncAirBaseV2) and device.device_type.startswith(MODEL_PREFIX)
        }
        LOGGER.info("Found %d Vital 100S device(s)", len(self.devices))
        return [
            Device(device.cid, device.device_name or device.device_type, device.device_type)
            for device in self.devices.values()
        ]

    async def close(self) -> None:
        client, self.client = self.client, None
        self.devices = {}
        if client is not None:
            await client.__aexit__(None, None, None)
            LOGGER.info("Closed the VeSync session")

    @staticmethod
    def forget(token_file: Path) -> None:
        token_file.unlink(missing_ok=True)
        LOGGER.info("Deleted the saved VeSync session")

    def _client(self) -> VeSync:
        if self.client is None:
            raise LevoitError(ErrorCode.SIGNED_OUT, "Sign in to VeSync first.")
        return self.client

    def _device(self, device_id: str) -> VeSyncAirBaseV2:
        self._client()
        device = self.devices.get(device_id)
        if device is None:
            raise LevoitError(ErrorCode.DEVICE_NOT_FOUND, "This purifier is not in the account.")
        return device

    async def status(self, device_id: str) -> Reading:
        device = self._device(device_id)
        response = await device.call_bypassv2_api("getPurifierStatus")
        try:
            fields = bypass_result(response)
            if not isinstance(fields, dict) or type(fields.get("powerSwitch")) is not int:
                raise rejected("VeSync did not return a usable purifier status.")
            if fields["powerSwitch"] not in (0, 1):
                raise rejected("VeSync returned an unknown power state.")
        except LevoitError:
            device.state.connection_status = ConnectionStatus.OFFLINE
            raise
        device.state.connection_status = ConnectionStatus.ONLINE
        return Reading(datetime.now(UTC), fields)

    async def history(self, device_id: str, start: int, end: int) -> list[tuple[int, int]]:
        """Return (Unix time, PM2.5) samples from `start` up to, not including, `end`.

        Readings VeSync marks as missing are skipped. A reading at `end` belongs to the next
        range, so every range of the same length expects the same number of readings.
        """
        client = self._client()
        device = self._device(device_id)
        # VeSync rejected requests ending between reporting hours.
        if start >= end or start % SECONDS_PER_HOUR or end % SECONDS_PER_HOUR:
            raise ValueError("VeSync history needs a range aligned to whole hours.")
        LOGGER.info("Loading VeSync PM2.5 history")
        samples: dict[int, int] = {}
        window_start = start
        while window_start < end:
            window_end = min(window_start + HISTORY_REQUEST_SECONDS, end)
            # This cloud endpoint uses the app's flat request, rather than a device command.
            response, _ = await client.async_call_api(
                HISTORY_ENDPOINT,
                "POST",
                {
                    "method": HISTORY_METHOD,
                    "traceId": str(time.time_ns() // 1_000_000),
                    "accountID": client.account_id,
                    "token": client.token,
                    "timeZone": client.time_zone,
                    "acceptLanguage": "en",
                    "userCountryCode": client.country_code,
                    "userRegion": client.current_region,
                    "deviceRegion": device.device_region or client.current_region,
                    "appVersion": "6.0.20",
                    "phoneOS": "Android 16",
                    "phoneBrand": "Android",
                    "debugMode": False,
                    "is24HourFormat": True,
                    "cid": device.cid,
                    "configModule": device.config_module,
                    "startTime": window_start,
                    "endTime": window_end,
                },
                Helpers.req_header_bypass(),
            )
            if not isinstance(response, dict):
                raise rejected("VeSync returned no air quality history.")
            if str(response.get("code")) != "0":
                raise rejected(
                    "VeSync could not load air quality history "
                    f"(code {response.get('code')}: {response.get('msg')})."
                )
            result = response.get("result")
            rows = result.get("airQuality") if isinstance(result, dict) else None
            if not isinstance(rows, list):
                raise rejected("VeSync returned an incomplete air quality history.")
            for row in rows:
                if not isinstance(row, dict):
                    continue
                timestamp, pm25 = row.get("timeStamp"), row.get("pm2p5")
                # Negative values mark missing readings.
                if (
                    type(timestamp) is int
                    and start <= timestamp < end
                    and type(pm25) is int
                    and pm25 >= 0
                ):
                    samples[timestamp] = pm25
            window_start = window_end
        LOGGER.info("Received %d VeSync PM2.5 readings", len(samples))
        return sorted(samples.items())

    async def _write(
        self,
        device_id: str,
        method: str,
        data: dict,
        fields: dict[str, int | str],
    ) -> Change:
        LOGGER.info("Sending purifier command %s", method)
        response = await self._device(device_id).call_bypassv2_api(method, data)
        bypass_result(response)
        return Change(fields)

    async def set_power(self, device_id: str, on: bool) -> Change:
        return await self._write(
            device_id,
            "setSwitch",
            {"powerSwitch": int(on), "switchIdx": 0},
            {"powerSwitch": int(on)},
        )

    async def set_mode(self, device_id: str, mode: str, manual_speed: int | None) -> Change:
        if mode not in FanMode:
            raise ValueError(f"Unsupported fan mode {mode!r}")
        if mode == "manual":
            # Manual mode is set through its speed, keeping the saved one when known.
            speed = manual_speed if manual_speed in FAN_SPEEDS else FAN_SPEEDS[0]
            return await self.set_speed(device_id, speed)
        return await self._write(
            device_id,
            "setPurifierMode",
            {"workMode": mode},
            {"powerSwitch": 1, "workMode": mode},
        )

    async def set_speed(self, device_id: str, speed: int) -> Change:
        if speed not in FAN_SPEEDS:
            raise ValueError(f"Unsupported fan speed {speed!r}")
        return await self._write(
            device_id,
            "setLevel",
            {"levelIdx": 0, "manualSpeedLevel": speed, "levelType": "wind"},
            {"powerSwitch": 1, "workMode": "manual", "manualSpeedLevel": speed},
        )

    async def set_auto(self, device_id: str, profile: str, room_size_sqft: int | None) -> Change:
        """Set the Auto profile. Only Efficient takes a room size."""
        if profile not in AutoProfile:
            raise ValueError(f"Unsupported Auto profile {profile!r}")
        fields: dict[str, int | str] = {"autoPreference.autoPreferenceType": profile}
        if profile == "efficient":
            if room_size_sqft is None or room_size_sqft <= 0:
                raise ValueError("Efficient Auto needs a positive room size")
            fields["autoPreference.roomSize"] = room_size_sqft
        elif room_size_sqft is None:
            # The purifier keeps its stored room size for other profiles, whatever is sent.
            room_size_sqft = IGNORED_ROOM_SIZE_SQFT
        else:
            raise ValueError("Only Efficient Auto takes a room size")
        # Firmware 2.0.00 rejects pyvesync's `autoPreference` key with code -1.
        return await self._write(
            device_id,
            "setAutoPreference",
            {"autoPreferenceType": profile, "roomSize": room_size_sqft},
            fields,
        )

    async def set_sleep_preference(self, device_id: str, data: dict[str, int | str]) -> Change:
        return await self._write(
            device_id,
            "setSleepPreference",
            data,
            {f"sleepPreference.{name}": value for name, value in data.items()},
        )

    async def set_display(self, device_id: str, on: bool) -> Change:
        try:
            return await self._write(
                device_id,
                "setDisplay",
                {"screenSwitch": int(on)},
                {"screenSwitch": int(on)},
            )
        except RejectedRequest as error:
            if error.vesync_code != NOT_SUPPORTED_CODE:
                raise
            # The purifier can take several seconds to apply a light detection change.
            raise LevoitError(
                ErrorCode.DISPLAY_FOLLOWS_LIGHT_DETECTION,
                "Light detection controls the display. Turn it off, then try again in a few "
                "seconds.",
            ) from error

    async def set_light_detection(self, device_id: str, on: bool) -> Change:
        return await self._write(
            device_id,
            "setLightDetection",
            {"lightDetectionSwitch": int(on)},
            {"lightDetectionSwitch": int(on)},
        )

    async def set_child_lock(self, device_id: str, on: bool) -> Change:
        return await self._write(
            device_id,
            "setChildLock",
            {"childLockSwitch": int(on)},
            {"childLockSwitch": int(on)},
        )

    async def _timers(self, device: VeSyncAirBaseV2) -> list[dict]:
        # The status reports remaining time only; the timer list also has IDs.
        result = bypass_result(await device.call_bypassv2_api("getTimerV2", {}))
        timers = result.get("timers") if isinstance(result, dict) else None
        if not isinstance(timers, list):
            raise rejected("VeSync did not return a usable timer list.")
        return timers

    async def schedules(self, device_id: str) -> list[dict]:
        device = self._device(device_id)
        LOGGER.info("Loading VeSync schedules")
        schedules: list[dict] = []
        ids: set[int] = set()
        # VeSync uses a row offset, so a short page does not mean there are no more.
        while True:
            data = {"index": len(schedules)}
            result = bypass_result(await device.call_bypassv2_api("getSchedulesV3", data))
            total = result.get("total") if isinstance(result, dict) else None
            page = result.get("schedules") if isinstance(result, dict) else None
            if type(total) is not int or not isinstance(page, list):
                raise rejected("VeSync returned an incomplete schedule list.")
            next_index = len(schedules) + len(page)
            if next_index > total or (not page and next_index < total):
                raise rejected("VeSync returned an inconsistent schedule list. Try again.")
            for entry in page:
                schedule_id = entry.get("id") if isinstance(entry, dict) else None
                if type(schedule_id) is not int or schedule_id in ids:
                    raise rejected("VeSync returned a missing or duplicate schedule ID. Try again.")
                ids.add(schedule_id)
            schedules.extend(page)
            if next_index == total:
                LOGGER.info("Received %d VeSync schedules", total)
                return schedules

    async def create_schedule(self, device_id: str, data: dict) -> int:
        return await self._write_schedule(device_id, "addScheduleV3", data)

    async def update_schedule(self, device_id: str, data: dict) -> int:
        return await self._write_schedule(device_id, "updScheduleV3", data)

    async def delete_schedule(self, device_id: str, schedule_id: int) -> int:
        return await self._write_schedule(device_id, "delScheduleV3", {"id": schedule_id})

    async def _write_schedule(self, device_id: str, method: str, data: dict) -> int:
        LOGGER.info("Sending purifier schedule command %s", method)
        device = self._device(device_id)
        result = bypass_result(await device.call_bypassv2_api(method, data))
        schedule_id = result.get("id") if isinstance(result, dict) else None
        if type(schedule_id) is not int or ("id" in data and schedule_id != data["id"]):
            raise rejected("VeSync did not confirm the requested schedule ID. Refresh the list.")
        return schedule_id

    # Firmware 2.0.00 rejects pyvesync's timer requests for this model (getTimer, and
    # addTimerV2 with tmgEvt), but accepts the V2 requests below.
    async def set_timer(self, device_id: str, hours: int) -> Change:
        if not 1 <= hours <= MAX_TIMER_HOURS:
            raise ValueError(f"Unsupported timer duration {hours!r}")
        if await self._timers(self._device(device_id)):
            raise LevoitError(ErrorCode.TIMER_ACTIVE, "VeSync already has an active timer.")
        seconds = hours * SECONDS_PER_HOUR
        power_off = {"type": "powerSwitch", "num": 0, "act": 0}
        return await self._write(
            device_id,
            "addTimerV2",
            {"startAct": [power_off], "total": seconds},
            {"timerRemain": seconds},
        )

    async def cancel_timer(self, device_id: str) -> Change:
        device = self._device(device_id)
        timers = await self._timers(device)
        timer_id = timers[0].get("id") if timers and isinstance(timers[0], dict) else None
        if type(timer_id) is not int:
            raise LevoitError(
                ErrorCode.TIMER_MISSING,
                "VeSync did not list a timer to cancel. Refresh the purifier.",
            )
        return await self._write(
            device_id, "delTimerV2", {"id": timer_id, "subDeviceNo": 0}, {"timerRemain": 0}
        )

    async def reset_filter(self, device_id: str) -> Change:
        return await self._write(device_id, "resetFilter", {}, {"filterLifePercent": 100})

    async def firmware(self, device_id: str) -> tuple[str | None, list[FirmwareUpdateInfoModel]]:
        """Check every firmware component on this purifier, even before a status read."""
        device = self._device(device_id)
        client = self._client()
        LOGGER.info("Checking VeSync firmware versions")
        response, _ = await client.async_call_api(
            FIRMWARE_ENDPOINT,
            "POST",
            RequestFirmwareModel(
                accountID=client.account_id,
                timeZone=client.time_zone,
                token=client.token,
                userCountryCode=client.country_code,
                cidList=[device.cid],
            ),
        )
        if not isinstance(response, dict) or type(response.get("code")) not in (int, str):
            raise rejected("VeSync returned no usable firmware information.")
        if str(response["code"]) != "0":
            raise RejectedRequest(str(response["code"]))
        try:
            info = ResponseFirmwareModel.from_dict(response)
        except (ValueError, LookupError, TypeError) as error:
            raise rejected("VeSync returned incomplete firmware information.") from error
        for item in info.result.cidFwInfoList:
            if item.deviceCid == device.cid:
                if item.code != 0:
                    raise RejectedRequest(str(item.code))
                LOGGER.info(
                    "Received versions for %d firmware components", len(item.firmUpdateInfos)
                )
                return device.current_firm_version, item.firmUpdateInfos
        raise rejected("VeSync did not return firmware information for this purifier.")
