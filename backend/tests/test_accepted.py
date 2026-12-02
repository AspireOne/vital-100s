from datetime import UTC, datetime, timedelta

from levoit.accepted import AcceptedSettings
from levoit.vesync import Change, Reading

START = datetime(2026, 12, 2, tzinfo=UTC)


def reading(elapsed: int = 0, **fields) -> Reading:
    return Reading(START + timedelta(seconds=elapsed), fields)


def test_old_speed_does_not_revert_an_accepted_command_or_hide_new_telemetry():
    settings = AcceptedSettings()
    settings.apply(Change({"manualSpeedLevel": 3}), reading(manualSpeedLevel=1), START)

    old = reading(180, manualSpeedLevel=1, PM25=17, childLockSwitch=1)
    assert settings.reconcile(old) == []
    current = settings.overlay(old)

    assert current.number("manualSpeedLevel") == 3
    assert current.number("PM25") == 17
    assert current.switch("childLockSwitch") is True
    assert old.number("manualSpeedLevel") == 1
    assert settings.pending() == {"manualSpeedLevel": START}


def test_confirmation_and_external_changes_end_the_hold_independently():
    settings = AcceptedSettings()
    original = reading(workMode="manual", manualSpeedLevel=1)
    settings.apply(Change({"workMode": "sleep", "manualSpeedLevel": 3}), original, START)

    new = reading(15, workMode="Sleep", manualSpeedLevel=4)
    assert settings.reconcile(new) == []

    assert not settings
    assert settings.overlay(new).mode == "sleep"
    assert settings.overlay(new).number("manualSpeedLevel") == 4


def test_latest_status_wins_after_grace_period():
    settings = AcceptedSettings()
    settings.apply(Change({"childLockSwitch": 1}), reading(childLockSwitch=0), START)

    still_old = reading(201, childLockSwitch=0)
    assert settings.reconcile(still_old) == ["childLockSwitch"]

    assert settings.overlay(still_old).switch("childLockSwitch") is False


def test_reversal_keeps_newest_choice_when_an_intermediate_value_arrives():
    settings = AcceptedSettings()
    previous = reading(manualSpeedLevel=1)
    settings.apply(Change({"manualSpeedLevel": 3}), previous, START)
    settings.apply(Change({"manualSpeedLevel": 1}), previous, START + timedelta(seconds=5))

    settings.reconcile(reading(10, manualSpeedLevel=1))
    intermediate = reading(100, manualSpeedLevel=3)
    settings.reconcile(intermediate)

    assert settings.overlay(intermediate).number("manualSpeedLevel") == 1


def test_timer_sync_matches_a_running_timer_even_when_seconds_have_decreased():
    settings = AcceptedSettings()
    settings.apply(Change({"timerRemain": 3600}), reading(timerRemain=0), START)

    current = reading(60, timerRemain=3540)
    settings.reconcile(current)

    assert not settings
    assert settings.overlay(current).number("timerRemain") == 3540


def test_auto_profile_can_sync_while_room_size_is_stale():
    settings = AcceptedSettings()
    previous = reading(autoPreference={"autoPreferenceType": "default", "roomSize": 0})
    settings.apply(
        Change({"autoPreference.autoPreferenceType": "efficient", "autoPreference.roomSize": 220}),
        previous,
        START,
    )

    partial = reading(60, autoPreference={"autoPreferenceType": "efficient", "roomSize": 0})
    settings.reconcile(partial)

    assert settings.accepted_at("autoPreference.autoPreferenceType") is None
    assert settings.overlay(partial).auto_preferences["roomSize"] == 220
    assert partial.auto_preferences["roomSize"] == 0
