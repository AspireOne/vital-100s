"""VeSync session and the Vital 100S cloud contract."""

import logging
import time
from dataclasses import dataclass
from datetime import datetime
from zoneinfo import ZoneInfo

from pyvesync import VeSync
from pyvesync.const import ConnectionStatus
from pyvesync.devices.vesyncpurifier import VeSyncAirBaseV2
from pyvesync.utils.errors import VeSyncLoginError, VeSyncRateLimitError, VeSyncTokenError
from pyvesync.utils.helpers import Helpers

LOGGER = logging.getLogger(__name__)
MODEL_PREFIX = "LAP-V102S"
DEVICE_TIME_ZONE = "Europe/Prague"
MODES = ("manual", "auto", "sleep", "pet")
AUTO_PROFILES = ("default", "quiet", "efficient")
DEFAULT_ROOM_SIZE_SQFT = 600
FAN_SPEEDS = (1, 2, 3, 4)
TIMER_HOURS = range(1, 25)
SECONDS_PER_HOUR = 3600
HISTORY_SAMPLE_SECONDS = 15 * 60
HISTORY_REQUEST_SECONDS = 7 * 24 * SECONDS_PER_HOUR
HISTORY_METHOD = "getHistoricalAirQualityData"
HISTORY_ENDPOINT = f"/cloud/v2/deviceManaged/{HISTORY_METHOD}"
DEVICE_OFFLINE_CODE = -11300030


class CloudError(Exception):
    """A device or connection error suitable for display."""


class DeviceOfflineError(CloudError):
    """VeSync reported that the purifier is offline."""


@dataclass(frozen=True)
class Device:
    key: str
    name: str
    model: str


@dataclass(frozen=True)
class Reading:
    at: datetime
    fields: dict

    def number(self, name: str) -> int | None:
        value = self.fields.get(name)
        return value if type(value) is int else None

    def switch(self, name: str) -> bool | None:
        value = self.number(name)
        return bool(value) if value in (0, 1) else None

    @property
    def pm25(self) -> int | None:
        value = self.number("PM25")
        return value if value is not None and value >= 0 else None

    @property
    def mode(self) -> str | None:
        value = self.fields.get("workMode")
        mode = value.casefold() if isinstance(value, str) else None
        return mode if mode in MODES else None

    @property
    def auto_preferences(self) -> dict:
        value = self.fields.get("autoPreference")
        return value if isinstance(value, dict) else {}


@dataclass(frozen=True)
class Change:
    fields: dict[str, int | str]


def error_message(error: Exception) -> str:
    if isinstance(error, CloudError):
        return str(error)
    if isinstance(error, VeSyncRateLimitError):
        return "VeSync is limiting requests. Wait a minute before trying again."
    if isinstance(error, (VeSyncLoginError, VeSyncTokenError)):
        return "VeSync rejected sign-in. Check the email, password, and account country."
    if isinstance(error, TimeoutError):
        return "VeSync took too long to respond."
    return "Could not reach VeSync or read its response. Try refreshing."


def bypass_result(response: dict | None) -> object:
    envelope = response
    for _ in range(2):
        if not isinstance(envelope, dict) or type(envelope.get("code")) not in (int, str):
            raise CloudError("VeSync returned an incomplete response.")
        code = str(envelope["code"])
        if code == str(DEVICE_OFFLINE_CODE):
            raise DeviceOfflineError("VeSync says the purifier is offline.")
        if code != "0":
            detail = f" ({code})" if code.lstrip("-").isdecimal() else ""
            raise CloudError(f"VeSync rejected the request{detail}.")
        envelope = envelope.get("result")
    return envelope


class PurifierCloud:
    def __init__(self) -> None:
        self.client: VeSync | None = None
        self.devices: dict[str, VeSyncAirBaseV2] = {}

    async def connect(self, email: str, password: str, country: str) -> list[Device]:
        await self.close()
        LOGGER.info("Signing into VeSync")
        self.client = VeSync(
            username=email,
            password=password,
            country_code=country,
            time_zone=DEVICE_TIME_ZONE,
            redact=True,
        )
        try:
            await self.client.__aenter__()
            if not await self.client.login():
                raise CloudError("VeSync could not sign in with these credentials.")
            if not await self.client.get_devices():
                raise CloudError("Signed in, but VeSync could not load your devices.")
            self.devices = {
                device.cid: device for device in self.client.devices.air_purifiers
                if device.device_type.startswith(MODEL_PREFIX)
            }
            if not self.devices:
                raise CloudError("No Vital 100S was found in this VeSync account.")
            LOGGER.info("Found %d Vital 100S device(s)", len(self.devices))
            return [
                Device(device.cid, device.device_name or device.device_type, device.device_type)
                for device in self.devices.values()
            ]
        except BaseException:
            await self.close()
            raise

    async def close(self) -> None:
        client, self.client = self.client, None
        self.devices.clear()
        if client is not None:
            await client.__aexit__(None, None, None)
            LOGGER.info("Closed the VeSync session")

    async def status(self, key: str) -> Reading:
        device = self.devices[key]
        response = await device.call_bypassv2_api("getPurifierStatus")
        try:
            fields = bypass_result(response)
            if not isinstance(fields, dict) or type(fields.get("powerSwitch")) is not int:
                raise CloudError("VeSync did not return a usable purifier status.")
            if fields["powerSwitch"] not in (0, 1):
                raise CloudError("VeSync returned an unknown power state.")
        except CloudError:
            device.state.connection_status = ConnectionStatus.OFFLINE
            raise
        device.state.connection_status = ConnectionStatus.ONLINE
        return Reading(datetime.now(ZoneInfo(DEVICE_TIME_ZONE)), fields)

    async def history(self, key: str, start: int, end: int) -> list[tuple[int, int]]:
        client = self.client
        if client is None:
            raise CloudError("Sign in to load air quality history.")
        if start >= end or start % SECONDS_PER_HOUR or end % SECONDS_PER_HOUR:
            raise CloudError("VeSync history needs a range aligned to whole hours.")
        device = self.devices[key]
        LOGGER.info("Loading VeSync PM2.5 history")
        samples: dict[int, int] = {}
        window_start = start
        while window_start < end:
            window_end = min(window_start + HISTORY_REQUEST_SECONDS, end)
            # This cloud endpoint uses the app's flat request, rather than a device command.
            response, _ = await client.async_call_api(
                HISTORY_ENDPOINT, "POST", {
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
                }, Helpers.req_header_bypass(),
            )
            if not isinstance(response, dict) or str(response.get("code")) != "0":
                raise CloudError("VeSync could not load air quality history. Try refreshing.")
            result = response.get("result")
            rows = result.get("airQuality") if isinstance(result, dict) else None
            if not isinstance(rows, list):
                raise CloudError("VeSync returned an incomplete air quality history.")
            for row in rows:
                if not isinstance(row, dict):
                    continue
                timestamp, pm25 = row.get("timeStamp"), row.get("pm2p5")
                if (
                    type(timestamp) is int and start <= timestamp <= end
                    and type(pm25) is int and pm25 >= 0
                ):
                    samples[timestamp] = pm25
            window_start = window_end
        LOGGER.info("Received %d VeSync PM2.5 readings", len(samples))
        return sorted(samples.items())

    async def _write(
        self,
        key: str,
        method: str,
        data: dict,
        fields: dict[str, int | str],
    ) -> Change:
        LOGGER.info("Sending purifier command %s", method)
        response = await self.devices[key].call_bypassv2_api(method, data)
        bypass_result(response)
        return Change(fields)

    async def set_power(self, key: str, on: bool) -> Change:
        return await self._write(
            key, "setSwitch", {"powerSwitch": int(on), "switchIdx": 0},
            {"powerSwitch": int(on)},
        )

    async def set_mode(self, key: str, mode: str, manual_speed: int | None) -> Change:
        if mode not in MODES:
            raise CloudError("Choose a supported fan mode.")
        if mode == "manual":
            return await self.set_speed(key, manual_speed if manual_speed in FAN_SPEEDS else 1)
        return await self._write(
            key, "setPurifierMode", {"workMode": mode},
            {"powerSwitch": 1, "workMode": mode},
        )

    async def set_speed(self, key: str, speed: int) -> Change:
        if speed not in FAN_SPEEDS:
            raise CloudError("Choose fan speed 1–4.")
        return await self._write(
            key, "setLevel", {"levelIdx": 0, "manualSpeedLevel": speed, "levelType": "wind"},
            {"powerSwitch": 1, "workMode": "manual", "manualSpeedLevel": speed},
        )

    async def set_auto(self, key: str, profile: str, room_size: int) -> Change:
        if profile not in AUTO_PROFILES or room_size <= 0:
            raise CloudError("Choose an Auto profile and enter a positive room size.")
        fields: dict[str, int | str] = {"autoPreference.autoPreferenceType": profile}
        if profile == "efficient":
            fields["autoPreference.roomSize"] = room_size
        return await self._write(
            key, "setAutoPreference", {"autoPreference": profile, "roomSize": room_size}, fields,
        )

    async def set_display(self, key: str, on: bool) -> Change:
        return await self._write(
            key, "setDisplay", {"screenSwitch": int(on)},
            {"screenSwitch": int(on)},
        )

    async def set_light_detection(self, key: str, on: bool) -> Change:
        return await self._write(
            key, "setLightDetection", {"lightDetectionSwitch": int(on)},
            {"lightDetectionSwitch": int(on)},
        )

    async def set_lock(self, key: str, on: bool) -> Change:
        return await self._write(
            key, "setChildLock", {"childLockSwitch": int(on)},
            {"childLockSwitch": int(on)},
        )

    async def set_timer(self, key: str, hours: int) -> Change:
        if hours not in TIMER_HOURS:
            raise CloudError("Choose a timer duration from 1 to 24 hours.")
        # Check the dedicated timer list, which carries IDs for cloud-set timers.
        # The controls also check the last known running state and panel-set timer.
        device = self.devices[key]
        timer_list = bypass_result(await device.call_bypassv2_api("getTimer"))
        if not isinstance(timer_list, dict):
            raise CloudError("VeSync did not return a usable timer list.")
        if timer_list.get("timers"):
            raise CloudError("VeSync already has an active timer.")
        LOGGER.info("Starting the purifier timer")
        seconds = hours * SECONDS_PER_HOUR
        if not await device.set_timer(seconds):
            raise CloudError("VeSync could not start the timer.")
        return Change({"timerRemain": seconds})

    async def cancel_timer(self, key: str) -> Change:
        # The status response has remaining time but no timer ID.
        device = self.devices[key]
        timer = await device.get_timer()
        if timer is None or timer.id is None:
            raise CloudError("VeSync did not list a timer to cancel. Refresh the purifier.")
        LOGGER.info("Cancelling the purifier timer")
        if not await device.clear_timer():
            raise CloudError("VeSync could not cancel the timer.")
        return Change({"timerRemain": 0})

    async def reset_filter(self, key: str) -> Change:
        return await self._write(key, "resetFilter", {}, {"filterLifePercent": 100})

    async def firmware(self, key: str) -> tuple[str | None, str | None]:
        if self.client is None or not await self.client.check_firmware():
            raise CloudError("VeSync did not return firmware information.")
        device = self.devices[key]
        return device.current_firm_version, device.latest_firm_version
