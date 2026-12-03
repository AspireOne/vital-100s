import json
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from levoit.app import create_app
from levoit.errors import ErrorCode, LevoitError
from levoit.models import DeviceState
from levoit.openapi import OPENAPI_FILE, document
from levoit.service import PurifierService

from .fakes import DEVICE, PASSWORD, FakeCloud, sleep_fields

DEVICE_URL = f"/api/devices/{DEVICE.id}"
SIGN_IN = {"email": "me@example.invalid", "password": PASSWORD, "countryCode": "CZ"}


@pytest.fixture
def cloud() -> FakeCloud:
    return FakeCloud()


@pytest.fixture
def client(cloud: FakeCloud, tmp_path: Path) -> Iterator[TestClient]:
    service = PurifierService(cloud, tmp_path / "session.json")
    with TestClient(create_app(service)) as client:
        yield client


@pytest.fixture
def signed_in(client: TestClient) -> TestClient:
    client.post("/api/session", json=SIGN_IN).raise_for_status()
    return client


def test_device_calls_before_sign_in_explain_why_they_fail(client):
    response = client.get(DEVICE_URL)

    assert response.status_code == 401
    assert response.json()["code"] == ErrorCode.SIGNED_OUT


def test_sign_in_and_out(client):
    assert client.get("/api/session").json() == {"status": "signed_out"}

    rejected = client.post("/api/session", json={**SIGN_IN, "password": "wrong"})
    assert rejected.status_code == 401
    assert rejected.json()["code"] == ErrorCode.SIGN_IN_REJECTED

    session = client.post("/api/session", json=SIGN_IN).json()
    assert session == {
        "status": "signed_in",
        "devices": [{"id": DEVICE.id, "name": DEVICE.name, "model": DEVICE.model}],
    }

    assert client.delete("/api/session").status_code == 204
    assert client.get(DEVICE_URL).status_code == 401


def test_sign_in_requires_a_country_code(client):
    response = client.post("/api/session", json={**SIGN_IN, "countryCode": "cz"})

    assert response.status_code == 422


def test_device_state_uses_the_api_field_names(signed_in):
    state = signed_in.post(f"{DEVICE_URL}/refresh").json()

    assert state["device"]["id"] == DEVICE.id
    assert state["status"]["pm25"] == 6
    assert state["status"]["manualSpeed"] == 2
    assert state["status"]["timer"]["remainingSeconds"] == 0
    assert state["raw"]["PM25"] == 6
    DeviceState.model_validate(state)


def test_unknown_device_is_not_found(signed_in):
    response = signed_in.get("/api/devices/other")

    assert response.status_code == 404
    assert response.json()["code"] == ErrorCode.DEVICE_NOT_FOUND


def test_command_returns_the_accepted_state(signed_in, cloud):
    response = signed_in.put(f"{DEVICE_URL}/manual-speed", json={"speed": 3})

    assert response.status_code == 200
    state = response.json()
    assert state["status"]["manualSpeed"] == 3
    assert [pending["setting"] for pending in state["pending"]] == ["manualSpeed"]
    assert cloud.sent[-1][0] == "setLevel"


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("manual-speed", {"speed": 5}),
        ("mode", {"mode": "turbo"}),
        ("auto-preference", {"profile": "efficient", "roomSizeSqft": 0}),
        ("auto-preference", {"profile": "efficient"}),
        ("auto-preference", {"profile": "quiet", "roomSizeSqft": 300}),
    ],
)
def test_invalid_commands_are_not_sent(signed_in, cloud, path, body):
    response = signed_in.put(f"{DEVICE_URL}/{path}", json=body)

    assert response.status_code == 422
    assert cloud.sent == []


def test_offline_purifier_is_reported(signed_in, cloud):
    cloud.status_failure = LevoitError(ErrorCode.DEVICE_OFFLINE, "VeSync says it is offline.")

    response = signed_in.post(f"{DEVICE_URL}/refresh")

    assert response.status_code == 503
    assert response.json() == {
        "code": ErrorCode.DEVICE_OFFLINE,
        "message": "VeSync says it is offline.",
    }
    assert signed_in.get(DEVICE_URL).json()["error"]["code"] == ErrorCode.DEVICE_OFFLINE


def test_timer_conflict(signed_in, cloud):
    signed_in.post(f"{DEVICE_URL}/refresh").raise_for_status()
    cloud.command_failure = LevoitError(ErrorCode.TIMER_ACTIVE, "A timer is running.")

    response = signed_in.post(f"{DEVICE_URL}/timer", json={"hours": 2})

    assert response.status_code == 409
    assert response.json()["code"] == ErrorCode.TIMER_ACTIVE


def test_history_ends_at_a_full_hour(signed_in):
    history = signed_in.get(f"{DEVICE_URL}/history", params={"hours": 24}).json()

    assert history["end"].endswith(":00:00Z")
    assert history["intervalSeconds"] == 900
    assert [sample["pm25"] for sample in history["samples"]] == [4, 0, 9]


def test_history_range_is_limited(signed_in):
    assert signed_in.get(f"{DEVICE_URL}/history", params={"hours": 0}).status_code == 422
    assert signed_in.get(f"{DEVICE_URL}/history", params={"hours": 673}).status_code == 422


def test_firmware(signed_in):
    assert signed_in.get(f"{DEVICE_URL}/firmware").json() == {
        "current": "1.0.0",
        "latest": "1.0.1",
        "components": [
            {
                "pluginName": "mcuFw",
                "currentVersion": "2.0.0",
                "latestVersion": "2.0.0",
                "releaseNotes": "Controller notes",
                "isMainFw": False,
            },
            {
                "pluginName": "mainFw",
                "currentVersion": "1.0.0",
                "latestVersion": "1.0.1",
                "releaseNotes": "Main firmware notes",
                "isMainFw": True,
            },
        ],
    }


def test_schedules_expose_disabled_entries_and_preserve_ve_sync_fields(signed_in):
    response = signed_in.get(f"{DEVICE_URL}/schedules")

    assert response.status_code == 200
    assert response.json() == [
        {
            "id": 1,
            "enabled": False,
            "type": 0,
            "repeat": 62,
            "tmgEvt": {"clkSec": 3600},
            "startAct": [{"type": "powerSwitch", "num": 0, "act": 0}],
            "delLock": False,
        }
    ]


def test_fixed_time_schedule_can_be_added_and_removed_independently(signed_in, cloud):
    original = cloud.schedule_rows[1].copy()
    created = signed_in.post(
        f"{DEVICE_URL}/schedules",
        json={
            "enabled": False,
            "clockSeconds": 8 * 3600,
            "repeat": 2,
            "behavior": {"on": True, "mode": "manual", "manualSpeed": 3, "display": False},
        },
    )

    assert created.status_code == 201
    schedule_id = created.json()["id"]
    method, payload = cloud.sent[0]
    assert method == "addScheduleV3"
    assert "id" not in payload
    assert payload["startAct"] == [
        {"type": "powerSwitch", "num": 0, "act": 1},
        {"type": "workMode", "num": 0, "act": "manual", "params": {"manualSpeedLevel": 3}},
        {"type": "screenSwitch", "num": 0, "act": 0},
    ]
    assert signed_in.delete(f"{DEVICE_URL}/schedules/{schedule_id}").status_code == 204
    assert cloud.schedule_rows == {1: original}


def test_schedule_edit_preserves_unedited_ve_sync_fields(signed_in, cloud):
    original = cloud.schedule_rows[1]
    original["startAct"].append({"type": "futureControl", "num": 0, "act": "saved"})
    original["name"] = "Morning"

    response = signed_in.patch(
        f"{DEVICE_URL}/schedules/1", json={"clockSeconds": 2 * 3600, "enabled": True}
    )

    assert response.status_code == 204
    assert cloud.sent == [
        ("updScheduleV3", {**original, "tmgEvt": {"clkSec": 2 * 3600}, "enabled": True})
    ]


def test_schedule_locked_by_ve_sync_cannot_be_deleted(signed_in, cloud):
    cloud.schedule_rows[1]["delLock"] = True

    response = signed_in.delete(f"{DEVICE_URL}/schedules/1")

    assert response.status_code == 409
    assert response.json()["code"] == ErrorCode.SCHEDULE_UNEDITABLE
    assert cloud.sent == []


def test_sleep_preference_updates_all_changed_fields_with_one_pending_setting(signed_in, cloud):
    reported = sleep_fields()
    cloud.fields["sleepPreference"] = {**reported, "unrecognizedField": 99}
    updated = {**reported, "sleepPreferenceType": "custom", "duringSleepMinutes": 420}

    response = signed_in.put(f"{DEVICE_URL}/sleep-preference", json=updated)

    assert response.status_code == 200
    assert cloud.sent == [("setSleepPreference", updated)]
    state = response.json()
    assert state["status"]["sleepPreference"] == updated
    assert state["raw"]["sleepPreference"] == {**reported, "unrecognizedField": 99}
    assert [entry["setting"] for entry in state["pending"]] == ["sleepPreference"]


def test_sleep_preference_cannot_be_written_when_the_purifier_omits_it(signed_in, cloud):
    response = signed_in.put(f"{DEVICE_URL}/sleep-preference", json=sleep_fields())

    assert response.status_code == 409
    assert response.json()["code"] == ErrorCode.SLEEP_PREFERENCE_UNAVAILABLE
    assert cloud.sent == []


def test_events_start_with_the_current_state(signed_in):
    with signed_in.stream("GET", f"{DEVICE_URL}/events") as response:
        assert response.headers["content-type"].startswith("text/event-stream")
        data = next(line for line in response.iter_lines() if line.startswith("data:"))

    state = DeviceState.model_validate(json.loads(data.removeprefix("data:")))
    assert state.device.id == DEVICE.id


def test_events_need_a_session(client):
    response = client.get(f"{DEVICE_URL}/events")

    assert response.status_code == 401


def test_committed_openapi_document_is_current():
    assert OPENAPI_FILE.read_text(encoding="utf-8") == document(), (
        "Run `uv run python -m levoit.openapi` and commit openapi.json."
    )


def test_only_efficient_auto_takes_a_room_size(signed_in, cloud):
    quiet = signed_in.put(f"{DEVICE_URL}/auto-preference", json={"profile": "quiet"})
    efficient = signed_in.put(
        f"{DEVICE_URL}/auto-preference", json={"profile": "efficient", "roomSizeSqft": 320}
    )

    assert quiet.status_code == 200
    assert efficient.json()["status"]["roomSizeSqft"] == 320
    assert [data for _, data in cloud.sent] == [
        {"autoPreferenceType": "quiet", "roomSize": 600},
        {"autoPreferenceType": "efficient", "roomSize": 320},
    ]
