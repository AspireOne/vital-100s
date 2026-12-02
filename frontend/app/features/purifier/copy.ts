/** Names and explanations of the purifier's settings and readings, mostly from the Tkinter app. */
import type { components } from "@generated/api/schema";

type FanMode = components["schemas"]["FanMode"];
type AutoProfile = components["schemas"]["AutoProfile"];
type Setting = components["schemas"]["Setting"];

/** `dimmedByLightDetection`: light detection limits the mode to medium speed in darkness. */
export const MODES: Record<
  FanMode,
  { label: string; description: string; dimmedByLightDetection: boolean }
> = {
  manual: {
    label: "Manual",
    description: "Runs at the speed you choose.",
    dimmedByLightDetection: false,
  },
  auto: {
    label: "Auto",
    description: "Adjusts the fan speed to the air quality.",
    dimmedByLightDetection: true,
  },
  sleep: {
    label: "Sleep",
    description:
      "Runs quietly. Sleep settings let you customize the fan before, during and after sleep.",
    dimmedByLightDetection: false,
  },
  pet: {
    label: "Pet",
    description: "Adjusts the fan speed to the air quality, tuned for pet hair and dander.",
    dimmedByLightDetection: true,
  },
};

export const MODE_ORDER: FanMode[] = ["manual", "auto", "sleep", "pet"];

/** The four fan steps. */
export const SPEEDS = [
  { value: 1, name: "Low" },
  { value: 2, name: "Medium" },
  { value: 3, name: "High" },
  { value: 4, name: "Turbo" },
] as const;

export const AUTO_PROFILES: Record<AutoProfile, { label: string; description: string }> = {
  default: { label: "Default", description: "Follows the air quality." },
  quiet: { label: "Quiet", description: "Follows the air quality, up to medium speed." },
  efficient: {
    label: "Efficient",
    description:
      "Starts at high speed for a time based on the room size, then follows the air quality.",
  },
};

export const AUTO_PROFILE_ORDER: AutoProfile[] = ["default", "quiet", "efficient"];

/** Levoit's air quality levels, from 1. Colors match the purifier's light ring. */
export const AIR_QUALITY_LEVELS = [
  { label: "Very good", tone: "status-info" },
  { label: "Good", tone: "status-success" },
  { label: "Moderate", tone: "status-warning" },
  { label: "Bad", tone: "status-error" },
] as const;

export const DISPLAY_HELP =
  "With display lights off, tapping a button on the purifier wakes the panel briefly. It goes dark again after about 6 seconds. The filter warning can still light up.";

export const DISPLAY_FOLLOWS_LIGHT_DETECTION =
  "Light detection controls the display. Turn light detection off to set the display yourself.";

export const LIGHT_DETECTION_HELP =
  "Uses room light to control the panel. In darkness the panel turns off in every mode, and Auto and Pet modes run at most at medium speed.";

export const LIGHT_DETECTION_SPEED_LIMIT =
  "Light detection is on, so in a dark room this mode runs at most at medium speed.";

export const CHILD_LOCK_HELP = "Locks the buttons on the purifier to prevent accidental changes.";

export const SETTING_NAMES: Record<Setting, string> = {
  power: "power",
  mode: "mode",
  manualSpeed: "manual speed",
  autoProfile: "Auto profile",
  roomSizeSqft: "room size",
  sleepPreference: "Sleep settings",
  display: "display lights",
  lightDetection: "light detection",
  childLock: "panel lock",
  timer: "off timer",
  filterLifePercent: "filter life",
};
