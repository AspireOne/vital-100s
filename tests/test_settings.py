import unittest
from datetime import UTC, datetime, timedelta

from levoit_desktop.cloud import Change, Reading
from levoit_desktop.settings import AcceptedSettings

START = datetime(2026, 12, 2, tzinfo=UTC)


def reading(elapsed: int = 0, **fields) -> Reading:
    # TODO: Mock
    return Reading(START + timedelta(seconds=elapsed), fields)


class AcceptedSettingsTests(unittest.TestCase):
    def test_old_speed_does_not_revert_an_accepted_command_or_hide_new_telemetry(self):
        settings = AcceptedSettings()
        settings.apply(Change({"manualSpeedLevel": 3}), reading(manualSpeedLevel=1), START)

        old = reading(180, manualSpeedLevel=1, PM25=17, childLockSwitch=1)
        self.assertFalse(settings.reconcile(old))
        current = settings.overlay(old)

        self.assertEqual(current.number("manualSpeedLevel"), 3)
        self.assertEqual(current.pm25, 17)
        self.assertIs(current.switch("childLockSwitch"), True)
        self.assertEqual(old.number("manualSpeedLevel"), 1)

    def test_confirmation_and_external_changes_end_the_hold_independently(self):
        settings = AcceptedSettings()
        original = reading(workMode="manual", manualSpeedLevel=1)
        settings.apply(Change({"workMode": "sleep", "manualSpeedLevel": 3}), original, START)

        new = reading(15, workMode="Sleep", manualSpeedLevel=4)
        self.assertFalse(settings.reconcile(new))

        self.assertFalse(settings)
        self.assertEqual(settings.overlay(new).mode, "sleep")
        self.assertEqual(settings.overlay(new).number("manualSpeedLevel"), 4)

    def test_latest_status_wins_after_grace_period(self):
        settings = AcceptedSettings()
        original = reading(childLockSwitch=0)
        settings.apply(Change({"childLockSwitch": 1}), original, START)

        still_old = reading(201, childLockSwitch=0)
        self.assertTrue(settings.reconcile(still_old))

        self.assertIs(settings.overlay(still_old).switch("childLockSwitch"), False)

    def test_reversal_keeps_newest_choice_when_an_intermediate_value_arrives(self):
        settings = AcceptedSettings()
        previous = reading(manualSpeedLevel=1)
        settings.apply(Change({"manualSpeedLevel": 3}), previous, START)
        settings.apply(Change({"manualSpeedLevel": 1}), previous, START + timedelta(seconds=5))

        settings.reconcile(reading(10, manualSpeedLevel=1))
        intermediate = reading(100, manualSpeedLevel=3)
        settings.reconcile(intermediate)

        self.assertEqual(settings.overlay(intermediate).number("manualSpeedLevel"), 1)

    def test_timer_sync_matches_a_running_timer_even_when_seconds_have_decreased(self):
        settings = AcceptedSettings()
        settings.apply(Change({"timerRemain": 3600}), reading(timerRemain=0), START)

        current = reading(60, timerRemain=3540)
        settings.reconcile(current)

        self.assertFalse(settings)
        self.assertEqual(settings.overlay(current).number("timerRemain"), 3540)

    def test_auto_profile_can_sync_while_room_size_is_stale(self):
        settings = AcceptedSettings()
        previous = reading(autoPreference={"autoPreferenceType": "default", "roomSize": 0})
        settings.apply(Change({
            "autoPreference.autoPreferenceType": "efficient", "autoPreference.roomSize": 220,
        }), previous, START)

        partial = reading(60, autoPreference={"autoPreferenceType": "efficient", "roomSize": 0})
        settings.reconcile(partial)

        self.assertIsNone(settings.accepted_at("autoPreference.autoPreferenceType"))
        self.assertEqual(settings.overlay(partial).auto_preferences["roomSize"], 220)
        self.assertEqual(partial.auto_preferences["roomSize"], 0)
