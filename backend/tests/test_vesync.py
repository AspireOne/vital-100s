from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from pyvesync import VeSync
from pyvesync.device_map import get_purifier
from pyvesync.devices.vesyncpurifier import VeSyncAirBaseV2
from pyvesync.models.vesync_models import ResponseDeviceDetailsModel

from levoit.errors import ErrorCode, LevoitError
from levoit.vesync import PurifierCloud

from .fakes import sleep_fields

pytestmark = pytest.mark.anyio
START = 1_767_225_600
WEEK = 604_800


def reply(result=None, *, code=0):
    return {"code": 0, "result": {"code": code, "result": result}}


def signed_in_cloud() -> PurifierCloud:
    cloud = PurifierCloud("Europe/Prague")
    cloud.client = VeSync(
        username="example@example.invalid",
        password="unused",
        country_code="CZ",
        time_zone="Europe/Prague",
    )
    cloud.client.set_credentials("test-token", "test-account", "CZ", "EU")
    return cloud


@pytest.fixture
def cloud() -> PurifierCloud:
    return signed_in_cloud()


@pytest.fixture
def device(cloud: PurifierCloud) -> SimpleNamespace:
    # TODO: Mock
    device = SimpleNamespace(state=SimpleNamespace(), call_bypassv2_api=AsyncMock())
    cloud.devices["purifier"] = device  # ty: ignore[invalid-assignment]
    return device


async def test_status_keeps_the_reported_fields(cloud, device):
    device.call_bypassv2_api.return_value = reply({"powerSwitch": 0, "PM25": 0, "errorCode": 7})

    reading = await cloud.status("purifier")

    assert reading.fields == {"powerSwitch": 0, "PM25": 0, "errorCode": 7}
    assert reading.switch("powerSwitch") is False
    assert reading.number("errorCode") == 7


async def test_status_without_a_power_state_is_rejected(cloud, device):
    device.call_bypassv2_api.return_value = reply({"PM25": 4})

    with pytest.raises(LevoitError) as error:
        await cloud.status("purifier")

    assert error.value.code == ErrorCode.VESYNC_REJECTED


async def test_offline_error_is_not_a_new_reading(cloud, device):
    device.call_bypassv2_api.return_value = reply(code=-11300030)

    with pytest.raises(LevoitError) as error:
        await cloud.status("purifier")

    assert error.value.code == ErrorCode.DEVICE_OFFLINE


async def test_unknown_device_is_reported(cloud):
    with pytest.raises(LevoitError) as error:
        await cloud.status("missing")

    assert error.value.code == ErrorCode.DEVICE_NOT_FOUND


async def test_commands_need_a_session():
    with pytest.raises(LevoitError) as error:
        await PurifierCloud("UTC").set_power("purifier", True)

    assert error.value.code == ErrorCode.SIGNED_OUT


async def test_ambient_light_does_not_prevent_changing_light_detection(cloud, device):
    device.call_bypassv2_api.return_value = reply({})

    change = await cloud.set_light_detection("purifier", True)

    device.call_bypassv2_api.assert_awaited_once_with(
        "setLightDetection", {"lightDetectionSwitch": 1}
    )
    assert change.fields == {"lightDetectionSwitch": 1}


async def test_accepted_speed_is_available_without_a_status_request(cloud, device):
    device.call_bypassv2_api.return_value = reply({})

    change = await cloud.set_speed("purifier", 2)

    assert change.fields == {"powerSwitch": 1, "workMode": "manual", "manualSpeedLevel": 2}
    device.call_bypassv2_api.assert_awaited_once_with(
        "setLevel", {"levelIdx": 0, "manualSpeedLevel": 2, "levelType": "wind"}
    )


async def test_manual_mode_keeps_the_saved_speed(cloud, device):
    device.call_bypassv2_api.return_value = reply({})

    await cloud.set_mode("purifier", "manual", 3)

    device.call_bypassv2_api.assert_awaited_once_with(
        "setLevel", {"levelIdx": 0, "manualSpeedLevel": 3, "levelType": "wind"}
    )


async def test_only_efficient_auto_reports_the_room_size(cloud, device):
    device.call_bypassv2_api.return_value = reply({})

    quiet = await cloud.set_auto("purifier", "quiet", None)
    efficient = await cloud.set_auto("purifier", "efficient", 300)

    assert quiet.fields == {"autoPreference.autoPreferenceType": "quiet"}
    assert efficient.fields == {
        "autoPreference.autoPreferenceType": "efficient",
        "autoPreference.roomSize": 300,
    }
    device.call_bypassv2_api.assert_awaited_with(
        "setAutoPreference", {"autoPreferenceType": "efficient", "roomSize": 300}
    )


async def test_rejected_cloud_command_does_not_produce_an_accepted_setting(cloud, device):
    device.call_bypassv2_api.return_value = reply(code=-11300030)

    with pytest.raises(LevoitError) as error:
        await cloud.set_mode("purifier", "sleep", 3)

    assert error.value.code == ErrorCode.DEVICE_OFFLINE


@pytest.fixture
def transport(cloud: PurifierCloud):
    """A real pyvesync purifier whose requests to VeSync are faked."""
    # TODO: Mock
    details = ResponseDeviceDetailsModel(
        deviceRegion="EU",
        isOwner=True,
        deviceName="Test purifier",
        cid="purifier",
        connectionType="WiFi",
        deviceType="LAP-V102S-WEU",
        type="wifi-air",
        configModule="ConfigModule",
    )
    feature_map = get_purifier(details.deviceType)
    assert cloud.client is not None
    assert feature_map is not None
    cloud.devices["purifier"] = VeSyncAirBaseV2(details, cloud.client, feature_map)
    with patch.object(VeSync, "async_call_api", new_callable=AsyncMock) as transport:
        yield transport


def sent(transport: AsyncMock) -> list[tuple[str, dict]]:
    payloads = [call.args[2].to_dict()["payload"] for call in transport.await_args_list]
    return [(payload["method"], payload["data"]) for payload in payloads]


async def test_firmware_check_does_not_depend_on_a_previous_status_read(cloud, transport):
    transport.return_value = (
        {
            "traceId": "test-trace",
            "code": 0,
            "msg": None,
            "result": {
                "cidFwInfoList": [
                    {
                        "deviceCid": "purifier",
                        "deviceName": "Test purifier",
                        "code": 0,
                        "msg": None,
                        "firmUpdateInfos": [
                            {
                                "pluginName": "mcuFw",
                                "currentVersion": "1.0.0",
                                "latestVersion": "1.0.1",
                                "isMainFw": False,
                                "releaseNotes": "Changelog",
                            },
                        ],
                    }
                ]
            },
        },
        200,
    )

    _, components = await cloud.firmware("purifier")

    assert [component.pluginName for component in components] == ["mcuFw"]
    assert components[0].releaseNotes == "Changelog"
    path, method, body = transport.await_args.args
    assert (path, method, body.to_dict()["cidList"]) == (
        "/cloud/v2/deviceManaged/getFirmwareUpdateInfoList",
        "POST",
        ["purifier"],
    )


async def test_sleep_preference_sends_the_full_object_without_a_wrapper(cloud, transport):
    transport.return_value = (reply(), 200)
    data = sleep_fields()

    await cloud.set_sleep_preference("purifier", data)

    assert sent(transport) == [("setSleepPreference", data)]


async def test_schedules_use_the_number_already_read_as_the_next_offset(cloud, transport):
    transport.side_effect = [
        (reply({"total": 2, "schedules": [{"id": 5, "enabled": False}]}), 200),
        (reply({"total": 2, "schedules": [{"id": 4, "enabled": True}]}), 200),
    ]

    schedules = await cloud.schedules("purifier")

    assert schedules == [{"id": 5, "enabled": False}, {"id": 4, "enabled": True}]
    assert sent(transport) == [
        ("getSchedulesV3", {"index": 0}),
        ("getSchedulesV3", {"index": 1}),
    ]


async def test_incomplete_schedule_list_errors_instead_of_polling_the_same_offset(cloud, transport):
    transport.return_value = (reply({"total": 1, "schedules": []}), 200)

    with pytest.raises(LevoitError, match="inconsistent schedule list"):
        await cloud.schedules("purifier")


async def test_timer_is_started_with_the_requests_the_firmware_accepts(cloud, transport):
    transport.side_effect = [(reply({"timers": []}), 200), (reply({"id": 1}), 200)]

    change = await cloud.set_timer("purifier", 2)

    assert sent(transport) == [
        ("getTimerV2", {}),
        (
            "addTimerV2",
            {"startAct": [{"type": "powerSwitch", "num": 0, "act": 0}], "total": 7200},
        ),
    ]
    assert change.fields == {"timerRemain": 7200}


async def test_timer_is_not_started_over_an_existing_timer(cloud, transport):
    transport.return_value = (reply({"timers": [{"id": 1, "remain": 60}]}), 200)

    with pytest.raises(LevoitError) as error:
        await cloud.set_timer("purifier", 1)

    assert error.value.code == ErrorCode.TIMER_ACTIVE
    assert [method for method, _ in sent(transport)] == ["getTimerV2"]


async def test_timer_is_cancelled_using_its_cloud_id(cloud, transport):
    transport.side_effect = [
        (reply({"timers": [{"id": 27, "remain": 400, "total": 3600}]}), 200),
        (reply({}), 200),
    ]

    change = await cloud.cancel_timer("purifier")

    assert sent(transport) == [("getTimerV2", {}), ("delTimerV2", {"id": 27, "subDeviceNo": 0})]
    assert change.fields == {"timerRemain": 0}


async def test_missing_timer_is_not_cancelled(cloud, transport):
    transport.return_value = (reply({"timers": []}), 200)

    with pytest.raises(LevoitError) as error:
        await cloud.cancel_timer("purifier")

    assert error.value.code == ErrorCode.TIMER_MISSING


async def test_display_rejected_under_light_detection_is_explained(cloud, transport):
    transport.return_value = (reply(code=11017000), 200)

    with pytest.raises(LevoitError) as error:
        await cloud.set_display("purifier", False)

    assert error.value.code == ErrorCode.DISPLAY_FOLLOWS_LIGHT_DETECTION


async def test_other_rejections_keep_the_vesync_code(cloud, transport):
    transport.return_value = (reply(code=11000000), 200)

    with pytest.raises(LevoitError, match="11000000") as error:
        await cloud.set_display("purifier", False)

    assert error.value.code == ErrorCode.VESYNC_REJECTED


@pytest.fixture
def history_device(cloud: PurifierCloud) -> None:
    # TODO: Mock
    cloud.devices["purifier"] = SimpleNamespace(  # ty: ignore[invalid-assignment]
        cid="purifier", config_module="ConfigModule", device_region="EU"
    )


@pytest.mark.usefixtures("history_device")
async def test_four_weeks_are_requested_in_aligned_windows_without_duplicate_points(cloud):
    end = START + 4 * WEEK
    with patch.object(VeSync, "async_call_api", new_callable=AsyncMock) as transport:
        transport.side_effect = [
            ({"code": 0, "result": {"airQuality": []}}, 200),
            (
                {
                    "code": 0,
                    "result": {
                        "airQuality": [
                            {"timeStamp": START + 2 * WEEK, "pm2p5": 7},
                            {"timeStamp": START + 2 * WEEK - 900, "pm2p5": -1},
                            {"timeStamp": START + WEEK + 900, "pm2p5": 0},
                        ]
                    },
                },
                200,
            ),
            (
                {
                    "code": 0,
                    "result": {
                        "airQuality": [
                            {"timeStamp": START + 2 * WEEK, "pm2p5": 7},
                            {"timeStamp": START + 2 * WEEK + 900, "pm2p5": None},
                        ]
                    },
                },
                200,
            ),
            (
                {
                    "code": 0,
                    "result": {
                        "airQuality": [
                            {"timeStamp": end, "pm2p5": 3},
                            {"timeStamp": end + 900, "pm2p5": 10},
                        ]
                    },
                },
                200,
            ),
        ]

        samples = await cloud.history("purifier", START, end)

    assert samples == [(START + WEEK + 900, 0), (START + 2 * WEEK, 7)]
    calls = [call.args for call in transport.await_args_list]
    assert [(body["startTime"], body["endTime"]) for _, _, body, _ in calls] == [
        (START, START + WEEK),
        (START + WEEK, START + 2 * WEEK),
        (START + 2 * WEEK, START + 3 * WEEK),
        (START + 3 * WEEK, end),
    ]
    path, method, body, _ = calls[0]
    assert path == "/cloud/v2/deviceManaged/getHistoricalAirQualityData"
    assert method == "POST"
    assert body["cid"] == "purifier"
    assert body["configModule"] == "ConfigModule"
    assert body["token"] == "test-token"


@pytest.mark.usefixtures("history_device")
async def test_rejected_history_does_not_appear_as_an_empty_chart(cloud):
    with patch.object(VeSync, "async_call_api", new_callable=AsyncMock) as transport:
        transport.return_value = ({"code": -11000017, "msg": "illegal argument"}, 200)

        with pytest.raises(LevoitError, match=r"could not load .* \(code -11000017: illegal"):
            await cloud.history("purifier", START, START + 86_400)
