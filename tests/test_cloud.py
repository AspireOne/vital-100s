import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from pyvesync import VeSync
from pyvesync.device_map import get_purifier
from pyvesync.devices.vesyncpurifier import VeSyncAirBaseV2
from pyvesync.models.vesync_models import ResponseDeviceDetailsModel

from levoit_desktop.cloud import CloudError, PurifierCloud


def reply(result=None, *, code=0):
    # TODO: Mock
    return {"code": 0, "result": {"code": code, "result": result}}


class VitalStatusTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.cloud = PurifierCloud()
        # TODO: Mock
        self.device = SimpleNamespace(state=SimpleNamespace(), call_bypassv2_api=AsyncMock())
        self.cloud.devices["purifier"] = self.device

    async def test_reported_zero_and_missing_pm_are_distinct(self):
        self.device.call_bypassv2_api.side_effect = [
            reply({"powerSwitch": 0, "PM25": 0, "errorCode": 7}),
            reply({"powerSwitch": 0, "errorCode": 7}),
        ]

        measured = await self.cloud.status("purifier")
        unavailable = await self.cloud.status("purifier")

        self.assertEqual(measured.pm25, 0)
        self.assertIsNone(unavailable.pm25)
        self.assertEqual(measured.number("errorCode"), 7)
        self.assertIs(measured.switch("powerSwitch"), False)

    async def test_offline_error_is_not_a_new_reading(self):
        self.device.call_bypassv2_api.return_value = reply(code=-11300030)

        with self.assertRaisesRegex(CloudError, "offline"):
            await self.cloud.status("purifier")

    async def test_ambient_light_does_not_prevent_changing_the_light_detection_setting(self):
        self.device.call_bypassv2_api.return_value = reply({})

        change = await self.cloud.set_light_detection("purifier", True)

        self.device.call_bypassv2_api.assert_awaited_once_with(
            "setLightDetection", {"lightDetectionSwitch": 1},
        )
        self.assertEqual(change.fields, {"lightDetectionSwitch": 1})

    async def test_accepted_speed_is_available_without_a_status_request(self):
        self.device.call_bypassv2_api.return_value = reply({})

        change = await self.cloud.set_speed("purifier", 2)

        self.assertEqual(change.fields, {
            "powerSwitch": 1, "workMode": "manual", "manualSpeedLevel": 2,
        })
        self.device.call_bypassv2_api.assert_awaited_once_with("setLevel", {
            "levelIdx": 0, "manualSpeedLevel": 2, "levelType": "wind",
        })

    async def test_rejected_cloud_command_does_not_produce_an_accepted_setting(self):
        self.device.call_bypassv2_api.return_value = reply(code=-11300030)

        with self.assertRaisesRegex(CloudError, "offline"):
            await self.cloud.set_mode("purifier", "sleep", 3)

    async def test_timer_is_cancelled_using_its_cloud_id(self):
        # TODO: Mock
        details = ResponseDeviceDetailsModel(
            deviceRegion="EU", isOwner=True, deviceName="Test purifier", cid="purifier",
            connectionType="WiFi", deviceType="LAP-V102S-WEU", type="wifi-air",
            configModule="ConfigModule",
        )
        manager = VeSync(username="example@example.invalid", password="unused", country_code="CZ")
        manager.set_credentials("test-token", "test-account", "CZ", "EU")
        self.cloud.devices["purifier"] = VeSyncAirBaseV2(
            details, manager, get_purifier(details.deviceType),
        )
        with patch.object(VeSync, "async_call_api", new_callable=AsyncMock) as transport:
            transport.side_effect = [
                (reply({"timers": [{"id": 27, "remain": 400, "total": 3600, "action": "off"}]}), 200),
                (reply({}), 200),
            ]
            change = await self.cloud.cancel_timer("purifier")

        payloads = [call.args[2].to_dict()["payload"] for call in transport.await_args_list]
        self.assertEqual(payloads[0]["method"], "getTimer")
        self.assertEqual(payloads[1]["method"], "delTimerV2")
        self.assertEqual(payloads[1]["data"], {"id": 27, "subDeviceNo": 0})
        self.assertEqual(change.fields, {"timerRemain": 0})

    async def test_timer_is_not_started_over_an_existing_timer(self):
        # TODO: Mock
        self.device.set_timer = AsyncMock(return_value=True)
        self.device.call_bypassv2_api.return_value = reply({"timers": [{"id": 27, "remain": 60}]})

        with self.assertRaisesRegex(CloudError, "already has an active timer"):
            await self.cloud.set_timer("purifier", 1)

        self.device.set_timer.assert_not_awaited()


class VitalHistoryTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.cloud = PurifierCloud()
        self.cloud.client = VeSync(
            username="example@example.invalid", password="unused", country_code="CZ",
            time_zone="Europe/Prague",
        )
        self.cloud.client.set_credentials("test-token", "test-account", "CZ", "EU")
        # TODO: Mock
        self.cloud.devices["purifier"] = SimpleNamespace(
            cid="purifier", config_module="ConfigModule", device_region="EU",
        )

    async def test_four_weeks_are_requested_in_aligned_windows_without_duplicate_points(self):
        start = 1_767_225_600
        week = 604_800
        end = start + 4 * week
        # TODO: Mock
        with patch.object(VeSync, "async_call_api", new_callable=AsyncMock) as transport:
            transport.side_effect = [
                ({"code": 0, "result": {"airQuality": []}}, 200),
                ({"code": 0, "result": {"airQuality": [
                    {"timeStamp": start + 2 * week, "pm2p5": 7},
                    {"timeStamp": start + 2 * week - 900, "pm2p5": -1},
                    {"timeStamp": start + week + 900, "pm2p5": 0},
                ]}}, 200),
                ({"code": 0, "result": {"airQuality": [
                    {"timeStamp": start + 2 * week, "pm2p5": 7},
                    {"timeStamp": start + 2 * week + 900, "pm2p5": None},
                ]}}, 200),
                ({"code": 0, "result": {"airQuality": [
                    {"timeStamp": end, "pm2p5": 3},
                    {"timeStamp": end + 900, "pm2p5": 10},
                ]}}, 200),
            ]

            samples = await self.cloud.history("purifier", start, end)

        self.assertEqual(samples, [
            (start + week + 900, 0), (start + 2 * week, 7), (end, 3),
        ])
        calls = [call.args for call in transport.await_args_list]
        self.assertEqual(
            [(body["startTime"], body["endTime"]) for _, _, body, _ in calls],
            [
                (start, start + week),
                (start + week, start + 2 * week),
                (start + 2 * week, start + 3 * week),
                (start + 3 * week, end),
            ],
        )
        path, method, body, _ = calls[0]
        self.assertEqual(path, "/cloud/v2/deviceManaged/getHistoricalAirQualityData")
        self.assertEqual(method, "POST")
        self.assertEqual(body["cid"], "purifier")
        self.assertEqual(body["configModule"], "ConfigModule")
        self.assertEqual(body["token"], "test-token")

    async def test_rejected_history_does_not_appear_as_an_empty_chart(self):
        # TODO: Mock
        with patch.object(VeSync, "async_call_api", new_callable=AsyncMock) as transport:
            transport.return_value = ({"code": -11000017, "msg": "illegal argument"}, 200)

            with self.assertRaisesRegex(CloudError, "could not load air quality history"):
                await self.cloud.history("purifier", 1_767_225_600, 1_767_312_000)
