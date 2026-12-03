import asyncio
from pathlib import Path

import pytest
from pyvesync.utils.errors import VeSyncServerError, VeSyncTokenError

from levoit import accepted
from levoit.errors import ErrorCode, LevoitError
from levoit.models import Connecting, SchedulePatch, Setting, SignedIn, SignedOut
from levoit.service import PurifierService

from .fakes import DEVICE, PASSWORD, FakeCloud

pytestmark = pytest.mark.anyio
FAST_POLL_SECONDS = 0.01


async def eventually(condition) -> None:
    async with asyncio.timeout(1):
        while not condition():
            await asyncio.sleep(FAST_POLL_SECONDS)


@pytest.fixture
def cloud() -> FakeCloud:
    return FakeCloud()


@pytest.fixture
def token_file(tmp_path: Path) -> Path:
    return tmp_path / "session.json"


@pytest.fixture
async def service(cloud: FakeCloud, token_file: Path):
    service = PurifierService(cloud, token_file, poll_seconds=FAST_POLL_SECONDS)
    await service.start()
    yield service
    await service.stop()


@pytest.fixture
async def signed_in(service: PurifierService) -> PurifierService:
    await service.sign_in("me@example.invalid", PASSWORD, "CZ")
    return service


async def test_sign_in_saves_the_session(service, token_file):
    session = await service.sign_in("me@example.invalid", PASSWORD, "CZ")

    assert isinstance(session.root, SignedIn)
    assert [device.id for device in session.root.devices] == [DEVICE.id]
    assert token_file.exists()


async def test_rejected_sign_in_forgets_the_previous_session(signed_in, token_file):
    with pytest.raises(LevoitError) as error:
        await signed_in.sign_in("me@example.invalid", "wrong", "CZ")

    assert error.value.code == ErrorCode.SIGN_IN_REJECTED
    assert isinstance(signed_in.session().root, SignedOut)
    assert not token_file.exists()


async def test_saved_session_is_restored_on_start(cloud, token_file):
    token_file.write_text("{}", encoding="utf-8")
    service = PurifierService(cloud, token_file)

    await service.start()
    assert isinstance(service.session().root, Connecting)

    await eventually(lambda: isinstance(service.session().root, SignedIn))
    await service.stop()


async def test_unreachable_vesync_keeps_restoring_and_reports_why(cloud, token_file):
    token_file.write_text("{}", encoding="utf-8")
    cloud.restore_failure = VeSyncServerError("down")
    service = PurifierService(cloud, token_file)

    await service.start()
    await eventually(lambda: getattr(service.session().root, "error", None) is not None)

    session = service.session().root
    assert isinstance(session, Connecting)
    assert session.error is not None
    assert session.error.code == ErrorCode.VESYNC_UNREACHABLE
    await service.stop()


async def test_rejected_saved_session_is_forgotten(cloud, token_file):
    token_file.write_text("{}", encoding="utf-8")
    cloud.restore_failure = VeSyncTokenError("expired")
    service = PurifierService(cloud, token_file)

    await service.start()

    await eventually(lambda: isinstance(service.session().root, SignedOut))
    assert not token_file.exists()
    await service.stop()


async def test_device_calls_need_a_session(service):
    with pytest.raises(LevoitError) as error:
        service.state(DEVICE.id)

    assert error.value.code == ErrorCode.SIGNED_OUT


async def test_command_reads_status_first_and_holds_the_accepted_setting(signed_in, cloud):
    state = await signed_in.command(DEVICE.id, lambda _: cloud.set_speed(DEVICE.id, 4))

    assert cloud.status_reads == 1
    assert state.status is not None
    assert state.status.manual_speed == 4
    assert [pending.setting for pending in state.pending] == [Setting.MANUAL_SPEED]
    assert state.raw is not None
    assert state.raw["manualSpeedLevel"] == 2

    stale = await signed_in.refresh(DEVICE.id)
    assert stale.status is not None
    assert stale.status.manual_speed == 4

    cloud.fields["manualSpeedLevel"] = 4
    confirmed = await signed_in.refresh(DEVICE.id)
    assert confirmed.status is not None
    assert confirmed.status.manual_speed == 4
    assert confirmed.pending == []


async def test_manual_mode_uses_the_held_speed(signed_in, cloud):
    await signed_in.command(DEVICE.id, lambda _: cloud.set_speed(DEVICE.id, 4))
    cloud.fields["workMode"] = "auto"
    await signed_in.command(
        DEVICE.id,
        lambda reading: cloud.set_mode(DEVICE.id, "manual", reading.number("manualSpeedLevel")),
    )

    assert cloud.sent[-1] == (
        "setLevel",
        {"levelIdx": 0, "manualSpeedLevel": 4, "levelType": "wind"},
    )


async def test_status_that_ignores_a_command_past_the_grace_period_is_reported(
    signed_in, cloud, monkeypatch
):
    monkeypatch.setattr(accepted, "STATUS_GRACE_SECONDS", 0)
    await signed_in.command(DEVICE.id, lambda _: cloud.set_child_lock(DEVICE.id, True))

    state = await signed_in.refresh(DEVICE.id)

    assert state.status is not None
    assert state.status.child_lock is False
    assert state.expired is not None
    assert state.expired.settings == [Setting.CHILD_LOCK]


async def test_accepted_timer_counts_down_from_its_acceptance(signed_in, cloud):
    state = await signed_in.command(DEVICE.id, lambda _: cloud.set_timer(DEVICE.id, 2))

    assert state.status is not None
    assert state.status.timer is not None
    assert state.status.timer.remaining_seconds == 7200
    assert state.status.timer.measured_at == state.pending[0].accepted_at


async def test_failed_read_keeps_the_last_status_and_reports_the_error(signed_in, cloud):
    await signed_in.refresh(DEVICE.id)
    cloud.status_failure = LevoitError(ErrorCode.DEVICE_OFFLINE, "Offline.")

    with pytest.raises(LevoitError):
        await signed_in.refresh(DEVICE.id)

    state = signed_in.state(DEVICE.id)
    assert state.status is not None
    assert state.error is not None
    assert state.error.code == ErrorCode.DEVICE_OFFLINE

    cloud.status_failure = None
    assert (await signed_in.refresh(DEVICE.id)).error is None


async def test_failed_command_changes_nothing(signed_in, cloud):
    await signed_in.refresh(DEVICE.id)
    cloud.command_failure = LevoitError(ErrorCode.DEVICE_OFFLINE, "Offline.")

    with pytest.raises(LevoitError):
        await signed_in.command(DEVICE.id, lambda _: cloud.set_power(DEVICE.id, False))

    state = signed_in.state(DEVICE.id)
    assert state.pending == []
    assert state.status is not None
    assert state.status.power is True


async def test_unexpected_failures_are_not_disguised(signed_in, cloud):
    cloud.status_failure = KeyError("powerSwitch")

    with pytest.raises(KeyError):
        await signed_in.refresh(DEVICE.id)

    error = signed_in.state(DEVICE.id).error
    assert error is not None
    assert error.code == ErrorCode.SERVER_ERROR
    assert "KeyError" in error.message


async def test_polling_continues_after_an_unexpected_failure(signed_in, cloud):
    cloud.status_failure = KeyError("powerSwitch")
    states = signed_in.watch(DEVICE.id)
    await anext(states)
    await eventually(lambda: cloud.status_reads >= 2)

    cloud.status_failure = None
    await eventually(lambda: signed_in.state(DEVICE.id).status is not None)
    await states.aclose()


async def test_rejected_token_ends_the_session(signed_in, cloud, token_file):
    cloud.status_failure = VeSyncTokenError("expired")

    with pytest.raises(LevoitError) as error:
        await signed_in.refresh(DEVICE.id)

    assert error.value.code == ErrorCode.SIGNED_OUT
    await eventually(lambda: not token_file.exists())
    assert isinstance(signed_in.session().root, SignedOut)


async def test_watchers_get_every_change_until_sign_out(signed_in, cloud):
    states = signed_in.watch(DEVICE.id)

    first = await anext(states)
    assert first.device.id == DEVICE.id

    await signed_in.command(DEVICE.id, lambda _: cloud.set_power(DEVICE.id, False))
    changed = await anext(states)
    while changed.status is None or changed.status.power:
        changed = await anext(states)

    await signed_in.sign_out()
    with pytest.raises(StopAsyncIteration):
        await anext(states)


async def test_status_is_polled_only_while_watched(signed_in, cloud):
    await asyncio.sleep(FAST_POLL_SECONDS * 5)
    assert cloud.status_reads == 0

    states = signed_in.watch(DEVICE.id)
    await anext(states)
    await asyncio.sleep(FAST_POLL_SECONDS * 5)
    assert cloud.status_reads >= 2

    await states.aclose()
    await asyncio.sleep(FAST_POLL_SECONDS * 2)
    reads = cloud.status_reads
    await asyncio.sleep(FAST_POLL_SECONDS * 5)
    assert cloud.status_reads == reads


async def test_queued_command_is_not_sent_after_its_session_ended(signed_in, cloud):
    await signed_in.refresh(DEVICE.id)
    release = asyncio.Event()

    async def stalled_command(_):
        await release.wait()
        return await cloud.set_power(DEVICE.id, False)

    first = asyncio.create_task(signed_in.command(DEVICE.id, stalled_command))
    queued = asyncio.create_task(
        signed_in.command(DEVICE.id, lambda _: cloud.set_child_lock(DEVICE.id, True))
    )
    await asyncio.sleep(0)
    await signed_in.sign_out()
    release.set()
    await asyncio.gather(first, return_exceptions=True)

    with pytest.raises(LevoitError) as error:
        await queued
    assert error.value.code == ErrorCode.SIGNED_OUT
    assert [method for method, _ in cloud.sent if method == "setChildLock"] == []


async def test_schedule_edit_cannot_write_after_its_session_ended(signed_in, cloud, monkeypatch):
    reading = asyncio.Event()
    release = asyncio.Event()
    original = cloud.schedules

    async def stalled_schedules(device_id: str) -> list[dict]:
        rows = await original(device_id)
        reading.set()
        await release.wait()
        return rows

    monkeypatch.setattr(cloud, "schedules", stalled_schedules)
    command = asyncio.create_task(
        signed_in.update_schedule(DEVICE.id, 1, SchedulePatch(enabled=True))
    )
    async with asyncio.timeout(1):
        await reading.wait()
    await signed_in.sign_in("me@example.invalid", PASSWORD, "CZ")
    release.set()

    with pytest.raises(LevoitError) as error:
        await command
    assert error.value.code == ErrorCode.SIGNED_OUT
    assert cloud.sent == []
    assert isinstance(signed_in.session().root, SignedIn)


async def test_late_failure_from_an_ended_session_keeps_the_new_session(signed_in, cloud):
    await signed_in.refresh(DEVICE.id)
    release = asyncio.Event()

    async def stalled_command(_):
        await release.wait()
        raise VeSyncTokenError("the previous session's token")

    command = asyncio.create_task(signed_in.command(DEVICE.id, stalled_command))
    await asyncio.sleep(0)
    await signed_in.sign_in("me@example.invalid", PASSWORD, "CZ")
    release.set()

    with pytest.raises(LevoitError):
        await command
    await asyncio.sleep(FAST_POLL_SECONDS)

    assert isinstance(signed_in.session().root, SignedIn)
