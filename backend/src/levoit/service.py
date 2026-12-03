"""The signed-in VeSync session and the shared state of each purifier.

Every client sees the same state, including commands VeSync accepted but does not report
yet. Status is polled only while at least one client watches the purifier.
"""

import asyncio
import logging
import time
from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import suppress
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from pydantic import TypeAdapter, ValidationError

from .accepted import AcceptedSettings
from .errors import ErrorCode, LevoitError, classify, described
from .models import (
    AirQualityHistory,
    ApiError,
    Connecting,
    Countdown,
    Device,
    DeviceState,
    ExpiredSettings,
    Firmware,
    FirmwareComponent,
    PendingSetting,
    Pm25Sample,
    PurifierStatus,
    Schedule,
    ScheduleBehavior,
    ScheduleCreate,
    SchedulePatch,
    Session,
    Setting,
    SignedIn,
    SignedOut,
    SleepPreference,
)
from .vesync import (
    HISTORY_SAMPLE_SECONDS,
    SECONDS_PER_HOUR,
    AutoProfile,
    Change,
    FanMode,
    PurifierCloud,
    Reading,
)
from .vesync import Device as CloudDevice

LOGGER = logging.getLogger(__name__)
POLL_SECONDS = 60
RESTORE_RETRY_SECONDS = 30
REQUEST_TIMEOUT_SECONDS = 35
FIXED_TIME_SCHEDULE = 0
SCHEDULE_LIST = TypeAdapter(list[Schedule])
SLEEP_PREFERENCE_FIELDS = tuple(
    field.serialization_alias or name for name, field in SleepPreference.model_fields.items()
)

# Status fields that commands change, keyed by the names `Change` and `AcceptedSettings` use.
SETTING_FIELDS = {
    "powerSwitch": Setting.POWER,
    "workMode": Setting.MODE,
    "manualSpeedLevel": Setting.MANUAL_SPEED,
    "autoPreference.autoPreferenceType": Setting.AUTO_PROFILE,
    "autoPreference.roomSize": Setting.ROOM_SIZE_SQFT,
    **{f"sleepPreference.{name}": Setting.SLEEP_PREFERENCE for name in SLEEP_PREFERENCE_FIELDS},
    "screenSwitch": Setting.DISPLAY,
    "lightDetectionSwitch": Setting.LIGHT_DETECTION,
    "childLockSwitch": Setting.CHILD_LOCK,
    "timerRemain": Setting.TIMER,
    "filterLifePercent": Setting.FILTER_LIFE_PERCENT,
}

type Command = Callable[[Reading], Awaitable[Change]]


def api_error(error: LevoitError) -> ApiError:
    return ApiError(code=error.code, message=error.message)


def _measurement(reading: Reading, name: str) -> int | None:
    value = reading.number(name)
    return value if value is not None and value >= 0 else None


def _countdown(reading: Reading, name: str, measured_at: datetime) -> Countdown | None:
    seconds = reading.number(name)
    if seconds is None:
        return None
    return Countdown(remaining_seconds=seconds, measured_at=measured_at)


def sleep_preference(reading: Reading) -> SleepPreference | None:
    value = reading.fields.get("sleepPreference")
    if not isinstance(value, dict):
        return None
    try:
        return SleepPreference.model_validate(
            {name: value[name] for name in SLEEP_PREFERENCE_FIELDS if name in value}, strict=True
        )
    except ValidationError:
        return None


def schedule_actions(behavior: ScheduleBehavior) -> list[dict]:
    actions: list[dict] = [{"type": "powerSwitch", "num": 0, "act": int(behavior.on)}]
    if behavior.mode is not None:
        mode: dict = {"type": "workMode", "num": 0, "act": behavior.mode.value}
        if behavior.mode == FanMode.MANUAL:
            mode["params"] = {"manualSpeedLevel": behavior.manual_speed}
        actions.append(mode)
    if behavior.display is not None:
        actions.append({"type": "screenSwitch", "num": 0, "act": int(behavior.display)})
    return actions


def purifier_status(reading: Reading, accepted: AcceptedSettings) -> PurifierStatus:
    """Describe a status reading that already has accepted commands applied."""
    power = reading.switch("powerSwitch")
    if power is None:
        raise ValueError("A purifier status always reports its power state.")
    preferences = reading.auto_preferences
    profile = preferences.get("autoPreferenceType")
    profile = profile.casefold() if isinstance(profile, str) else None
    room_size = preferences.get("roomSize")
    mode = reading.mode
    return PurifierStatus(
        power=power,
        mode=FanMode(mode) if mode else None,
        manual_speed=reading.number("manualSpeedLevel"),
        fan_speed=reading.number("fanSpeedLevel"),
        pm25=_measurement(reading, "PM25"),
        pm1=_measurement(reading, "PM1"),
        pm10=_measurement(reading, "PM10"),
        air_quality_level=reading.number("AQLevel"),
        air_quality_percent=reading.number("AQPercent"),
        filter_life_percent=reading.number("filterLifePercent"),
        display=reading.switch("screenSwitch"),
        display_lit=reading.switch("screenState"),
        light_detection=reading.switch("lightDetectionSwitch"),
        ambient_light=reading.number("environmentLightState"),
        child_lock=reading.switch("childLockSwitch"),
        auto_profile=AutoProfile(profile) if profile in AutoProfile else None,
        room_size_sqft=room_size if type(room_size) is int and room_size > 0 else None,
        sleep_preference=sleep_preference(reading),
        # An accepted timer counts down from when VeSync accepted it.
        timer=_countdown(
            reading,
            "timerRemain",
            accepted.accepted_at("timerRemain") or reading.at,
        ),
        efficient_high_speed=_countdown(reading, "efficientModeTimeRemain", reading.at),
        error_code=reading.number("errorCode"),
        schedule_count=reading.number("scheduleCount"),
        filter_cover_open=reading.switch("filterOpenState"),
        fan_rotate_angle=reading.number("fanRotateAngle"),
    )


@dataclass(eq=False)
class Purifier:
    """What the server knows about one purifier during a signed-in session."""

    device: Device
    accepted: AcceptedSettings = field(default_factory=AcceptedSettings)
    reading: Reading | None = None
    error: LevoitError | None = None
    expired: ExpiredSettings | None = None
    commands: asyncio.Lock = field(default_factory=asyncio.Lock)
    refreshing: asyncio.Task[None] | None = None
    last_refresh: float = float("-inf")
    watchers: set[asyncio.Queue[None]] = field(default_factory=set)
    watched: asyncio.Event = field(default_factory=asyncio.Event)
    poller: asyncio.Task[None] | None = None
    ended: bool = False

    def require_active_session(self) -> None:
        if self.ended:
            raise LevoitError(
                ErrorCode.SIGNED_OUT,
                "The VeSync session ended before the command was sent. Try again.",
            )

    def publish(self) -> None:
        for queue in self.watchers:
            if queue.empty():
                queue.put_nowait(None)

    def state(self) -> DeviceState:
        reading = self.reading
        pending = {SETTING_FIELDS[name]: at for name, at in self.accepted.pending().items()}
        return DeviceState(
            device=self.device,
            status=(
                purifier_status(self.accepted.overlay(reading), self.accepted) if reading else None
            ),
            read_at=reading.at if reading else None,
            pending=[
                PendingSetting(setting=setting, accepted_at=at) for setting, at in pending.items()
            ],
            expired=self.expired,
            error=api_error(self.error) if self.error else None,
            raw=reading.fields if reading else None,
        )


class PurifierService:
    def __init__(
        self,
        cloud: PurifierCloud,
        token_file: Path,
        poll_seconds: float = POLL_SECONDS,
    ) -> None:
        self.cloud = cloud
        self.token_file = token_file
        self.poll_seconds = poll_seconds
        self._signed_in = False
        # Counts sessions, so a late failure from an ended session cannot end the next one.
        self._generation = 0
        self._restorer: asyncio.Task[None] | None = None
        self._restore_error: LevoitError | None = None
        self._ending: asyncio.Task[None] | None = None
        self._auth = asyncio.Lock()
        self._purifiers: dict[str, Purifier] = {}

    async def start(self) -> None:
        if self.token_file.exists():
            self._restorer = asyncio.create_task(self._restore())

    async def stop(self) -> None:
        await self._cancel_restore()
        if self._ending is not None:
            await self._ending
        async with self._auth:
            await self._end_purifiers()
            await self.cloud.close()

    def session(self) -> Session:
        if self._signed_in:
            return Session(
                SignedIn(
                    status="signed_in",
                    devices=[purifier.device for purifier in self._purifiers.values()],
                )
            )
        if self._restorer is not None and not self._restorer.done():
            error = self._restore_error
            return Session(
                Connecting(status="connecting", error=api_error(error) if error else None)
            )
        return Session(SignedOut(status="signed_out"))

    async def sign_in(self, email: str, password: str, country_code: str) -> Session:
        await self._cancel_restore()
        async with self._auth:
            await self._end_session()
            # A failed sign-in must not leave the previous session to be restored later.
            self.cloud.forget(self.token_file)
            devices = await self._call(
                self.cloud.sign_in(email, password, country_code, self.token_file),
            )
            self._begin(devices)
        LOGGER.info("Signed in")
        return self.session()

    async def sign_out(self) -> None:
        await self._cancel_restore()
        async with self._auth:
            await self._end_session()
            self.cloud.forget(self.token_file)
        LOGGER.info("Signed out")

    def state(self, device_id: str) -> DeviceState:
        return self._purifier(device_id).state()

    async def refresh(self, device_id: str) -> DeviceState:
        purifier = self._purifier(device_id)
        await self._refresh(purifier)
        return purifier.state()

    async def command(self, device_id: str, send: Command) -> DeviceState:
        """Send a command and hold the accepted setting against stale status reads."""
        purifier = self._purifier(device_id)
        async with purifier.commands:
            # A command queued behind another can outlive the session it was sent in.
            purifier.require_active_session()
            if purifier.reading is None:
                await self._refresh(purifier)
            reading = purifier.reading
            if reading is None:
                raise RuntimeError("A successful refresh always stores a reading.")
            change = await self._call(send(purifier.accepted.overlay(reading)))
            # Compare with the newest reading, which a poll may have replaced meanwhile.
            purifier.accepted.apply(change, purifier.reading or reading, datetime.now(UTC))
            purifier.expired = None
            purifier.publish()
        return purifier.state()

    async def history(self, device_id: str, hours: int) -> AirQualityHistory:
        self._purifier(device_id)
        end = int(time.time()) // SECONDS_PER_HOUR * SECONDS_PER_HOUR
        start = end - hours * SECONDS_PER_HOUR
        samples = await self._call(self.cloud.history(device_id, start, end))
        return AirQualityHistory(
            start=datetime.fromtimestamp(start, UTC),
            end=datetime.fromtimestamp(end, UTC),
            interval_seconds=HISTORY_SAMPLE_SECONDS,
            samples=[
                Pm25Sample(at=datetime.fromtimestamp(at, UTC), pm25=pm25) for at, pm25 in samples
            ],
        )

    async def set_sleep_preference(
        self, device_id: str, preference: SleepPreference
    ) -> DeviceState:
        async def send(reading: Reading) -> Change:
            if sleep_preference(reading) is None:
                raise LevoitError(
                    ErrorCode.SLEEP_PREFERENCE_UNAVAILABLE,
                    "VeSync did not report usable Sleep mode settings for this purifier.",
                )
            return await self.cloud.set_sleep_preference(
                device_id, preference.model_dump(mode="json")
            )

        return await self.command(device_id, send)

    async def firmware(self, device_id: str) -> Firmware:
        self._purifier(device_id)
        installed, updates = await self._call(self.cloud.firmware(device_id))
        main = next((update for update in updates if update.isMainFw), None)
        return Firmware(
            current=(main.currentVersion if main else installed) or None,
            latest=(main.latestVersion or None) if main else None,
            components=[
                FirmwareComponent(
                    plugin_name=update.pluginName,
                    current_version=update.currentVersion,
                    latest_version=update.latestVersion,
                    is_main_fw=update.isMainFw,
                    release_notes=update.releaseNotes,
                )
                for update in updates
            ],
        )

    async def schedules(self, device_id: str) -> list[Schedule]:
        self._purifier(device_id)
        rows = await self._call(self.cloud.schedules(device_id))
        try:
            return SCHEDULE_LIST.validate_python(rows, strict=True)
        except ValidationError as error:
            LOGGER.warning(
                "VeSync returned invalid schedules (%d validation errors)", error.error_count()
            )
            raise LevoitError(
                ErrorCode.VESYNC_REJECTED, "VeSync returned a schedule in an unexpected format."
            ) from error

    async def create_schedule(self, device_id: str, plan: ScheduleCreate) -> int:
        data = {
            "type": FIXED_TIME_SCHEDULE,
            "enabled": plan.enabled,
            "repeat": plan.repeat,
            "tmgEvt": {"clkSec": plan.clock_seconds},
            "startAct": schedule_actions(plan.behavior),
            "delLock": False,
        }
        return await self._schedule_command(
            device_id, lambda _: self.cloud.create_schedule(device_id, data)
        )

    async def update_schedule(self, device_id: str, schedule_id: int, patch: SchedulePatch) -> None:
        async def send(purifier: Purifier) -> None:
            schedule = await self._schedule_for_write(purifier, schedule_id)
            if patch.enabled is not None:
                schedule["enabled"] = patch.enabled
            if schedule.get("type") != FIXED_TIME_SCHEDULE and any(
                value is not None for value in (patch.clock_seconds, patch.repeat, patch.behavior)
            ):
                raise LevoitError(
                    ErrorCode.SCHEDULE_UNEDITABLE, "Only fixed-time schedules can be edited."
                )
            if patch.clock_seconds is not None:
                timing = schedule.get("tmgEvt")
                if not isinstance(timing, dict):
                    raise LevoitError(
                        ErrorCode.VESYNC_REJECTED, "VeSync omitted the schedule time."
                    )
                schedule["tmgEvt"] = {**timing, "clkSec": patch.clock_seconds}
            if patch.repeat is not None:
                schedule["repeat"] = patch.repeat
            if patch.behavior is not None:
                schedule["startAct"] = schedule_actions(patch.behavior)
            await self.cloud.update_schedule(device_id, schedule)

        await self._schedule_command(device_id, send)

    async def delete_schedule(self, device_id: str, schedule_id: int) -> None:
        async def send(purifier: Purifier) -> None:
            schedule = await self._schedule_for_write(purifier, schedule_id)
            if schedule.get("delLock"):
                raise LevoitError(
                    ErrorCode.SCHEDULE_UNEDITABLE, "VeSync locks this schedule against deletion."
                )
            await self.cloud.delete_schedule(device_id, schedule_id)

        await self._schedule_command(device_id, send)

    async def _schedule_for_write(self, purifier: Purifier, schedule_id: int) -> dict:
        schedules = await self.cloud.schedules(purifier.device.id)
        purifier.require_active_session()
        for schedule in schedules:
            if schedule["id"] == schedule_id:
                return schedule.copy()
        raise LevoitError(ErrorCode.SCHEDULE_MISSING, "VeSync no longer lists this schedule.")

    async def _schedule_command[T](
        self, device_id: str, send: Callable[[Purifier], Awaitable[T]]
    ) -> T:
        purifier = self._purifier(device_id)
        async with purifier.commands:
            purifier.require_active_session()
            return await self._call(send(purifier))

    async def watch(self, device_id: str) -> AsyncGenerator[DeviceState]:
        """Yield the purifier's state now and after every change, until sign-out."""
        purifier = self._purifier(device_id)
        changes: asyncio.Queue[None] = asyncio.Queue(maxsize=1)
        purifier.watchers.add(changes)
        purifier.watched.set()
        LOGGER.info("A client started watching (%d watching)", len(purifier.watchers))
        try:
            yield purifier.state()
            while True:
                await changes.get()
                if purifier.ended:
                    return
                yield purifier.state()
        finally:
            purifier.watchers.discard(changes)
            if not purifier.watchers:
                purifier.watched.clear()
            LOGGER.info("A client stopped watching (%d watching)", len(purifier.watchers))

    def _purifier(self, device_id: str) -> Purifier:
        if not self._signed_in:
            raise LevoitError(ErrorCode.SIGNED_OUT, "Sign in to VeSync first.")
        purifier = self._purifiers.get(device_id)
        if purifier is None:
            raise LevoitError(ErrorCode.DEVICE_NOT_FOUND, "This purifier is not in the account.")
        return purifier

    async def _call[T](self, operation: Awaitable[T]) -> T:
        """Await a VeSync operation and translate its failure into a `LevoitError`."""
        generation = self._generation
        try:
            async with asyncio.timeout(REQUEST_TIMEOUT_SECONDS):
                return await operation
        except Exception as failure:
            error = classify(failure)
            if error is None:
                raise
            if error is not failure:
                LOGGER.warning("VeSync request failed (%s)", type(failure).__name__)
            if (
                error.code == ErrorCode.SIGNED_OUT
                and self._signed_in
                and generation == self._generation
            ):
                self._expire_session()
            if error is failure:
                raise
            raise error from failure

    async def _refresh(self, purifier: Purifier) -> None:
        """Read the status, joining a read that is already running."""
        if purifier.refreshing is None or purifier.refreshing.done():
            purifier.refreshing = asyncio.create_task(self._read_status(purifier))
        await asyncio.shield(purifier.refreshing)

    async def _read_status(self, purifier: Purifier) -> None:
        try:
            reading = await self._call(self.cloud.status(purifier.device.id))
        except Exception as failure:
            if isinstance(failure, LevoitError):
                LOGGER.warning("Could not read the purifier status (%s)", failure.code)
                purifier.error = failure
            else:
                LOGGER.exception("Reading the purifier status failed unexpectedly")
                purifier.error = LevoitError(
                    ErrorCode.SERVER_ERROR,
                    f"The server failed to read the status ({described(failure)}).",
                )
            purifier.publish()
            raise
        finally:
            purifier.last_refresh = time.monotonic()
        if purifier.reading is None:
            LOGGER.info("Received the first status of %s", purifier.device.model)
        expired = purifier.accepted.reconcile(reading)
        if expired:
            LOGGER.info("VeSync kept reporting previous settings past the grace period")
            purifier.expired = ExpiredSettings(
                settings=list(dict.fromkeys(SETTING_FIELDS[name] for name in expired)),
                at=reading.at,
            )
        purifier.reading, purifier.error = reading, None
        purifier.publish()

    async def _poll(self, purifier: Purifier) -> None:
        # The next poll starts a full interval after the previous read finished.
        while True:
            await purifier.watched.wait()
            delay = purifier.last_refresh + self.poll_seconds - time.monotonic()
            if delay > 0:
                await asyncio.sleep(delay)
                continue
            # `_read_status` logs and publishes every failure; the next poll tries again.
            with suppress(Exception):
                await self._refresh(purifier)

    async def _restore(self) -> None:
        while True:
            async with self._auth:
                try:
                    devices = await self._call(self.cloud.restore(self.token_file))
                except LevoitError as error:
                    if error.code == ErrorCode.SIGNED_OUT:
                        LOGGER.warning("VeSync rejected the saved session")
                        self.cloud.forget(self.token_file)
                        return
                    self._restore_error = error
                    LOGGER.warning("Could not restore the VeSync session (%s)", error.code)
                else:
                    self._restore_error = None
                    if devices is not None:
                        self._begin(devices)
                        LOGGER.info("Restored the VeSync session")
                    return
            await asyncio.sleep(RESTORE_RETRY_SECONDS)

    async def _cancel_restore(self) -> None:
        restorer, self._restorer = self._restorer, None
        if restorer is not None:
            restorer.cancel()
            with suppress(asyncio.CancelledError):
                await restorer
        self._restore_error = None

    def _begin(self, devices: list[CloudDevice]) -> None:
        self._purifiers = {
            device.id: Purifier(Device(id=device.id, name=device.name, model=device.model))
            for device in devices
        }
        for purifier in self._purifiers.values():
            purifier.poller = asyncio.create_task(self._poll(purifier))
        self._generation += 1
        self._signed_in = True

    def _expire_session(self) -> None:
        # A separate task, so that a poller that hits the error can be cancelled.
        if self._ending is None or self._ending.done():
            LOGGER.warning("VeSync ended the session")
            self._ending = asyncio.create_task(self.sign_out())

    async def _end_session(self) -> None:
        await self._end_purifiers()
        await self.cloud.close()

    async def _end_purifiers(self) -> None:
        self._signed_in = False
        purifiers, self._purifiers = self._purifiers, {}
        tasks = []
        for purifier in purifiers.values():
            purifier.ended = True
            purifier.publish()
            tasks += [task for task in (purifier.poller, purifier.refreshing) if task is not None]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
