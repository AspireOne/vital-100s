"""Request and response bodies of the HTTP API."""

from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue, RootModel, model_validator
from pydantic.alias_generators import to_camel

from .errors import ErrorCode
from .vesync import FAN_SPEEDS, MAX_TIMER_HOURS, SECONDS_PER_HOUR, AutoProfile, FanMode

MAX_SLEEP_PREPARATION_MINUTES = 4 * 60 - 1
MAX_DURING_SLEEP_MINUTES = 12 * 60 - 1
SLEEP_AUTO_SPEED = 5
SCHEDULE_REPEAT_MASK = 0b11111110
type ScheduleClock = Annotated[int, Field(ge=0, lt=24 * SECONDS_PER_HOUR, strict=True)]
type ScheduleRepeat = Annotated[
    int, Field(ge=0, le=SCHEDULE_REPEAT_MASK, multiple_of=2, strict=True)
]


class ApiModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        validate_by_name=True,
        serialize_by_alias=True,
        frozen=True,
        # Reject unknown request fields instead of silently dropping them.
        extra="forbid",
    )


class Setting(StrEnum):
    """A setting that a command changes, as named in `PurifierStatus`."""

    POWER = "power"
    MODE = "mode"
    MANUAL_SPEED = "manualSpeed"
    AUTO_PROFILE = "autoProfile"
    ROOM_SIZE_SQFT = "roomSizeSqft"
    SLEEP_PREFERENCE = "sleepPreference"
    DISPLAY = "display"
    LIGHT_DETECTION = "lightDetection"
    CHILD_LOCK = "childLock"
    TIMER = "timer"
    FILTER_LIFE_PERCENT = "filterLifePercent"


class ApiError(ApiModel):
    code: ErrorCode
    message: str = Field(description="Explanation suitable for display.")


class Device(ApiModel):
    id: str = Field(description="VeSync CID of the purifier.")
    name: str
    model: str = Field(description="VeSync model code, including the regional suffix.")


class SignedOut(ApiModel):
    status: Literal["signed_out"]


class Connecting(ApiModel):
    """A saved session is being resumed after the server started."""

    status: Literal["connecting"]
    error: ApiError | None = Field(description="Why the latest attempt failed, if it did.")


class SignedIn(ApiModel):
    status: Literal["signed_in"]
    devices: list[Device]


class Session(RootModel[SignedOut | Connecting | SignedIn]):
    root: SignedOut | Connecting | SignedIn = Field(discriminator="status")


class SignInRequest(ApiModel):
    email: str = Field(min_length=1)
    password: str = Field(min_length=1)
    country_code: str = Field(
        pattern="^[A-Z]{2}$",
        description="Account country in ISO 3166-1 alpha-2 format.",
    )


class Countdown(ApiModel):
    remaining_seconds: int = Field(description="Seconds left at `measuredAt`.")
    measured_at: datetime


class SleepPreference(ApiModel):
    sleep_preference_type: Literal["default", "custom"]
    cleaning_before_bed_switch: Literal[0, 1]
    cleaning_before_bed_speed_level: int = Field(ge=0, le=max(FAN_SPEEDS), strict=True)
    cleaning_before_bed_minutes: int = Field(ge=1, le=MAX_SLEEP_PREPARATION_MINUTES, strict=True)
    white_noise_sleep_aid_switch: Literal[0, 1]
    white_noise_sleep_aid_speed_level: int = Field(ge=0, le=max(FAN_SPEEDS), strict=True)
    white_noise_sleep_aid_minutes: int = Field(ge=1, le=MAX_SLEEP_PREPARATION_MINUTES, strict=True)
    during_sleep_speed_level: int = Field(
        ge=0, le=SLEEP_AUTO_SPEED, strict=True, description="0 is minimum speed and 5 is Auto."
    )
    during_sleep_minutes: int = Field(ge=1, le=MAX_DURING_SLEEP_MINUTES, strict=True)
    after_wake_up_power_switch: Literal[0, 1]
    after_wake_up_work_mode: Literal[FanMode.MANUAL, FanMode.AUTO, FanMode.PET]
    after_wake_up_fan_speed_level: int = Field(ge=min(FAN_SPEEDS), le=max(FAN_SPEEDS), strict=True)


class PurifierStatus(ApiModel):
    """The purifier's status, with accepted commands applied.

    A null value means VeSync did not report the field or reported an unknown value.
    """

    power: bool
    mode: FanMode | None
    manual_speed: int | None = Field(description="Speed saved for Manual mode.")
    fan_speed: int | None = Field(
        description="Speed reported by the fan. Standby and automatic modes can report values "
        f"outside 1–{max(FAN_SPEEDS)}.",
    )
    pm25: int | None = Field(description="PM2.5 in µg/m³.")
    pm1: int | None = Field(description="PM1 in µg/m³.")
    pm10: int | None = Field(description="PM10 in µg/m³.")
    air_quality_level: int | None = Field(description="Levoit's indicator, from 1 (very good).")
    air_quality_percent: int | None
    filter_life_percent: int | None
    display: bool | None = Field(description="Whether the display lights setting is on.")
    display_lit: bool | None = Field(description="Whether the panel is lit right now.")
    light_detection: bool | None
    ambient_light: int | None = Field(
        description="Light sensor state. 0 means no light, 1 means light. Others are unknown.",
    )
    child_lock: bool | None
    auto_profile: AutoProfile | None
    room_size_sqft: int | None = Field(description="Room size used by Efficient Auto.")
    sleep_preference: SleepPreference | None
    timer: Countdown | None = Field(description="Off timer. Zero seconds means no timer.")
    efficient_high_speed: Countdown | None = Field(
        description="Initial high-speed phase of Efficient Auto.",
    )
    error_code: int | None = Field(description="Device fault code. 0 means no fault.")
    schedule_count: int | None
    filter_cover_open: bool | None
    fan_rotate_angle: int | None


class PendingSetting(ApiModel):
    setting: Setting
    accepted_at: datetime


class ExpiredSettings(ApiModel):
    """Accepted settings that VeSync still reported differently after the grace period."""

    settings: list[Setting]
    at: datetime


class DeviceState(ApiModel):
    device: Device
    status: PurifierStatus | None = Field(description="Null until the first status read.")
    read_at: datetime | None = Field(description="When the server received `raw`.")
    pending: list[PendingSetting] = Field(
        description="Accepted settings shown in `status` that VeSync does not report yet.",
    )
    expired: ExpiredSettings | None = Field(
        description="Set when VeSync kept reporting the previous settings. Cleared by the next "
        "accepted command.",
    )
    error: ApiError | None = Field(description="Why the latest status read failed, if it did.")
    raw: dict[str, JsonValue] | None = Field(
        description="Latest status response from VeSync, without accepted commands applied.",
    )


class Switch(ApiModel):
    on: bool


class ModeRequest(ApiModel):
    mode: FanMode


class ManualSpeedRequest(ApiModel):
    speed: int = Field(ge=min(FAN_SPEEDS), le=max(FAN_SPEEDS))


class EfficientAutoPreference(ApiModel):
    profile: Literal[AutoProfile.EFFICIENT]
    room_size_sqft: int = Field(
        gt=0, description="Sets how long the initial high-speed phase runs."
    )


class FixedAutoPreference(ApiModel):
    """A profile that does not use the room size."""

    profile: Literal[AutoProfile.DEFAULT, AutoProfile.QUIET]


class AutoPreferenceRequest(RootModel[EfficientAutoPreference | FixedAutoPreference]):
    root: EfficientAutoPreference | FixedAutoPreference = Field(discriminator="profile")


class TimerRequest(ApiModel):
    hours: int = Field(ge=1, le=MAX_TIMER_HOURS)


class ScheduleAction(ApiModel):
    model_config = ConfigDict(extra="allow")

    type: str
    num: int
    act: JsonValue
    params: dict[str, JsonValue] | None = None


class ScheduleTime(ApiModel):
    model_config = ConfigDict(extra="allow")

    clk_sec: ScheduleClock = Field(description="Local time in seconds after midnight.")
    start_ts: int | None = None
    total_days: int | None = None


class ScheduleSun(ApiModel):
    model_config = ConfigDict(extra="allow")

    is_rise: bool
    ofs_sec: int = Field(description="Offset from sunrise or sunset in seconds.")


class Schedule(ApiModel):
    """A VeSync schedule, including any fields the app does not interpret."""

    model_config = ConfigDict(extra="allow")

    id: int
    enabled: bool
    type: int
    repeat: int = Field(description="Bit mask of repeat days. Monday is bit 1. Zero runs once.")
    name: str | None = None
    del_lock: bool | None = None
    tmg_evt: ScheduleTime | None = None
    sun_evt: ScheduleSun | None = None
    start_act: list[ScheduleAction]


class ScheduleBehavior(ApiModel):
    on: bool
    mode: FanMode | None = None
    manual_speed: int | None = Field(default=None, ge=min(FAN_SPEEDS), le=max(FAN_SPEEDS))
    display: bool | None = None

    @model_validator(mode="after")
    def validate_options(self):
        if not self.on and (self.mode is not None or self.display is not None):
            raise ValueError("Standby schedules cannot set the mode or display.")
        if (self.mode == FanMode.MANUAL) != (self.manual_speed is not None):
            raise ValueError("Manual schedules need a fan speed. Other modes leave it unset.")
        return self


class ScheduleCreate(ApiModel):
    enabled: bool
    clock_seconds: ScheduleClock
    repeat: ScheduleRepeat
    behavior: ScheduleBehavior


class SchedulePatch(ApiModel):
    enabled: bool | None = None
    clock_seconds: ScheduleClock | None = None
    repeat: ScheduleRepeat | None = None
    behavior: ScheduleBehavior | None = None

    @model_validator(mode="after")
    def validate_changes(self):
        if all(
            value is None
            for value in (self.enabled, self.clock_seconds, self.repeat, self.behavior)
        ):
            raise ValueError("Provide at least one schedule change.")
        return self


class ScheduleId(ApiModel):
    id: int


class Pm25Sample(ApiModel):
    at: datetime
    pm25: int = Field(description="PM2.5 in µg/m³.")


class AirQualityHistory(ApiModel):
    start: datetime
    end: datetime = Field(
        description="The latest full hour, not included: its reading comes with the next hour."
    )
    interval_seconds: int = Field(description="Spacing of readings. Larger gaps mean missing data.")
    samples: list[Pm25Sample]


class FirmwareComponent(ApiModel):
    plugin_name: str
    current_version: str
    latest_version: str
    is_main_fw: bool
    release_notes: str


class Firmware(ApiModel):
    current: str | None
    latest: str | None
    components: list[FirmwareComponent]


class Health(ApiModel):
    status: Literal["ok"]
