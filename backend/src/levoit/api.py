"""HTTP routes. The service owns behavior; routes only translate HTTP."""

from collections.abc import AsyncIterable
from contextlib import aclosing
from http import HTTPStatus
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Path, Query, Request
from fastapi.responses import JSONResponse
from fastapi.sse import EventSourceResponse

from .errors import HTTP_STATUS, ErrorCode, LevoitError
from .models import (
    AirQualityHistory,
    ApiError,
    AutoPreferenceRequest,
    DeviceState,
    EfficientAutoPreference,
    Firmware,
    Health,
    ManualSpeedRequest,
    ModeRequest,
    Schedule,
    ScheduleCreate,
    ScheduleId,
    SchedulePatch,
    Session,
    SignInRequest,
    SleepPreference,
    Switch,
    TimerRequest,
)
from .service import PurifierService
from .vesync import Reading

MAX_HISTORY_HOURS = 28 * 24


API_ERROR_CONTENT = {
    "application/json": {"schema": {"$ref": f"#/components/schemas/{ApiError.__name__}"}},
}


def error_responses(*codes: ErrorCode) -> dict[int | str, dict[str, Any]]:
    # Errors are always JSON. FastAPI would describe a `model` with the route's media type,
    # which is wrong for the event stream.
    return {HTTP_STATUS[code].value: {"content": API_ERROR_CONTENT} for code in codes}


SESSION_ERRORS = (
    ErrorCode.RATE_LIMITED,
    ErrorCode.VESYNC_REJECTED,
    ErrorCode.VESYNC_UNREACHABLE,
    ErrorCode.VESYNC_TIMEOUT,
)
DEVICE_ERRORS = (
    ErrorCode.SIGNED_OUT,
    ErrorCode.DEVICE_NOT_FOUND,
    ErrorCode.DEVICE_OFFLINE,
    *SESSION_ERRORS,
)


async def levoit_error_handler(_: Request, error: Exception) -> JSONResponse:
    if not isinstance(error, LevoitError):
        raise error
    body = ApiError(code=error.code, message=error.message)
    return JSONResponse(body.model_dump(mode="json"), status_code=HTTP_STATUS[error.code])


def get_service(request: Request) -> PurifierService:
    return request.app.state.service


Service = Annotated[PurifierService, Depends(get_service)]
DeviceId = Annotated[str, Path(alias="deviceId", description="VeSync CID of the purifier.")]
ScheduleKey = Annotated[int, Path(alias="scheduleId", description="VeSync schedule ID.")]

router = APIRouter()
devices = APIRouter(prefix="/devices/{deviceId}", responses=error_responses(*DEVICE_ERRORS))


@router.get("/health")
async def health() -> Health:
    return Health(status="ok")


@router.get("/session")
async def get_session(service: Service) -> Session:
    return service.session()


@router.post(
    "/session",
    responses=error_responses(ErrorCode.SIGN_IN_REJECTED, *SESSION_ERRORS),
    description="Sign in with the VeSync account. The server keeps the session token, "
    "and keeps the password in memory only, to renew the token until restart.",
)
async def sign_in(body: SignInRequest, service: Service) -> Session:
    return await service.sign_in(body.email, body.password, body.country_code)


@router.delete("/session", status_code=HTTPStatus.NO_CONTENT)
async def sign_out(service: Service) -> None:
    await service.sign_out()


@devices.get("")
async def get_device_state(device_id: DeviceId, service: Service) -> DeviceState:
    return service.state(device_id)


def watched_device(device_id: DeviceId, service: Service) -> str:
    # Checked before streaming starts, so that the client gets an error status.
    service.state(device_id)
    return device_id


@devices.get(
    "/events",
    response_class=EventSourceResponse,
    description="Server-sent events. Each event's data is a JSON `DeviceState`: the current "
    "state first, then the state after every change. Status is polled while a client "
    "watches. The stream ends when the session ends.",
)
async def watch_device(
    device_id: Annotated[str, Depends(watched_device)],
    service: Service,
) -> AsyncIterable[DeviceState]:
    # Closing explicitly stops the watch as soon as the client disconnects.
    async with aclosing(service.watch(device_id)) as states:
        async for state in states:
            yield state


@devices.post("/refresh")
async def refresh_device(device_id: DeviceId, service: Service) -> DeviceState:
    return await service.refresh(device_id)


@devices.put("/power")
async def set_power(device_id: DeviceId, body: Switch, service: Service) -> DeviceState:
    return await service.command(device_id, lambda _: service.cloud.set_power(device_id, body.on))


@devices.put("/mode", description="Manual mode keeps the saved manual speed.")
async def set_mode(device_id: DeviceId, body: ModeRequest, service: Service) -> DeviceState:
    def send(reading: Reading):
        return service.cloud.set_mode(device_id, body.mode, reading.number("manualSpeedLevel"))

    return await service.command(device_id, send)


@devices.put("/manual-speed", description="Also switches to Manual mode.")
async def set_manual_speed(
    device_id: DeviceId,
    body: ManualSpeedRequest,
    service: Service,
) -> DeviceState:
    return await service.command(
        device_id, lambda _: service.cloud.set_speed(device_id, body.speed)
    )


@devices.put("/auto-preference")
async def set_auto_preference(
    device_id: DeviceId,
    body: AutoPreferenceRequest,
    service: Service,
) -> DeviceState:
    preference = body.root
    room_size = (
        preference.room_size_sqft if isinstance(preference, EfficientAutoPreference) else None
    )
    return await service.command(
        device_id,
        lambda _: service.cloud.set_auto(device_id, preference.profile, room_size),
    )


@devices.put("/display", responses=error_responses(ErrorCode.DISPLAY_FOLLOWS_LIGHT_DETECTION))
async def set_display(device_id: DeviceId, body: Switch, service: Service) -> DeviceState:
    return await service.command(
        device_id,
        lambda _: service.cloud.set_display(device_id, body.on),
    )


@devices.put("/sleep-preference", responses=error_responses(ErrorCode.SLEEP_PREFERENCE_UNAVAILABLE))
async def set_sleep_preference(
    device_id: DeviceId, body: SleepPreference, service: Service
) -> DeviceState:
    return await service.set_sleep_preference(device_id, body)


@devices.put("/light-detection")
async def set_light_detection(
    device_id: DeviceId,
    body: Switch,
    service: Service,
) -> DeviceState:
    return await service.command(
        device_id,
        lambda _: service.cloud.set_light_detection(device_id, body.on),
    )


@devices.put("/child-lock")
async def set_child_lock(device_id: DeviceId, body: Switch, service: Service) -> DeviceState:
    return await service.command(
        device_id,
        lambda _: service.cloud.set_child_lock(device_id, body.on),
    )


@devices.post("/timer", responses=error_responses(ErrorCode.TIMER_ACTIVE))
async def start_timer(device_id: DeviceId, body: TimerRequest, service: Service) -> DeviceState:
    return await service.command(
        device_id,
        lambda _: service.cloud.set_timer(device_id, body.hours),
    )


@devices.delete("/timer", responses=error_responses(ErrorCode.TIMER_MISSING))
async def cancel_timer(device_id: DeviceId, service: Service) -> DeviceState:
    return await service.command(device_id, lambda _: service.cloud.cancel_timer(device_id))


@devices.get("/schedules", response_model_exclude_unset=True)
async def get_schedules(device_id: DeviceId, service: Service) -> list[Schedule]:
    """All saved purifier schedules, including disabled ones."""
    return await service.schedules(device_id)


@devices.post("/schedules", status_code=HTTPStatus.CREATED)
async def create_schedule(
    device_id: DeviceId, body: ScheduleCreate, service: Service
) -> ScheduleId:
    """Create a fixed-time purifier schedule."""
    return ScheduleId(id=await service.create_schedule(device_id, body))


@devices.patch(
    "/schedules/{scheduleId}",
    status_code=HTTPStatus.NO_CONTENT,
    responses=error_responses(ErrorCode.SCHEDULE_MISSING, ErrorCode.SCHEDULE_UNEDITABLE),
)
async def update_schedule(
    device_id: DeviceId, schedule_id: ScheduleKey, body: SchedulePatch, service: Service
) -> None:
    """Change a schedule while keeping the fields it already has."""
    await service.update_schedule(device_id, schedule_id, body)


@devices.delete(
    "/schedules/{scheduleId}",
    status_code=HTTPStatus.NO_CONTENT,
    responses=error_responses(ErrorCode.SCHEDULE_MISSING, ErrorCode.SCHEDULE_UNEDITABLE),
)
async def delete_schedule(device_id: DeviceId, schedule_id: ScheduleKey, service: Service) -> None:
    """Delete an unlocked schedule."""
    await service.delete_schedule(device_id, schedule_id)


@devices.post("/filter-reset", description="Sets filter life to 100% after a replacement.")
async def reset_filter(device_id: DeviceId, service: Service) -> DeviceState:
    return await service.command(device_id, lambda _: service.cloud.reset_filter(device_id))


@devices.get("/history")
async def get_air_quality_history(
    device_id: DeviceId,
    service: Service,
    hours: Annotated[int, Query(ge=1, le=MAX_HISTORY_HOURS)],
) -> AirQualityHistory:
    """PM2.5 readings for the given number of hours up to the latest full hour."""
    return await service.history(device_id, hours)


@devices.get("/firmware")
async def get_firmware(device_id: DeviceId, service: Service) -> Firmware:
    return await service.firmware(device_id)


router.include_router(devices)
