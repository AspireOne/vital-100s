# VeSync coverage

What the backend exposes, what VeSync's cloud is known to offer for the Vital 100S, and
what is still missing.

> [!NOTE]
> This reference covers the EU Vital 100S (`LAP-V102S-WEU`). It draws on pyvesync,
> the official Android app (VeSync 6.0.20, build 800), and live requests to VeSync EU
> with firmware 2.0.00. The [coverage limits](#coverage-limits) list options whose
> availability is unclear. Probe reads first. A guessed write can change the purifier's
> settings.

## Backend endpoints

All paths start with `/api`. Device paths start with `/devices/{deviceId}`, where
`deviceId` is the purifier's VeSync CID. [`openapi.json`](openapi.json) has the full
request and response schemas.

| Endpoint | Purpose | VeSync requests |
| --- | --- | --- |
| `GET /health` | Liveness check | None |
| `GET /session` | Signed out, resuming a saved session, or signed in with the device list | None |
| `POST /session` | Sign in and save the session token | Sign-in, device list |
| `DELETE /session` | Sign out and delete the saved token | None |
| `GET {device}` | Shared purifier state, with accepted commands applied | None |
| `GET {device}/events` | Server-sent `DeviceState` events; polls status while watched | `getPurifierStatus` |
| `POST {device}/refresh` | Read status now | `getPurifierStatus` |
| `PUT {device}/power` | Turn on or put in standby | `setSwitch` |
| `PUT {device}/mode` | Manual, Auto, Sleep or Pet | `setPurifierMode`, or `setLevel` for Manual |
| `PUT {device}/manual-speed` | Speed 1–4; switches to Manual | `setLevel` |
| `PUT {device}/auto-preference` | Auto profile; room size for Efficient | `setAutoPreference` |
| `PUT {device}/sleep-preference` | Default or Custom Sleep settings | `setSleepPreference` |
| `PUT {device}/display` | Display lights | `setDisplay` |
| `PUT {device}/light-detection` | Light detection | `setLightDetection` |
| `PUT {device}/child-lock` | Panel lock | `setChildLock` |
| `POST {device}/timer` | Start an off timer of 1–24 hours | `getTimerV2`, `addTimerV2` |
| `DELETE {device}/timer` | Cancel the off timer | `getTimerV2`, `delTimerV2` |
| `GET {device}/schedules` | Read saved schedules, including disabled ones | `getSchedulesV3` |
| `POST {device}/schedules` | Create a fixed-time schedule | `addScheduleV3` |
| `PATCH {device}/schedules/{scheduleId}` | Enable, disable or edit a schedule | `getSchedulesV3`, `updScheduleV3` |
| `DELETE {device}/schedules/{scheduleId}` | Delete an unlocked schedule | `getSchedulesV3`, `delScheduleV3` |
| `POST {device}/filter-reset` | Set filter life to 100% | `resetFilter` |
| `GET {device}/history` | 15-minute PM2.5 readings, up to 4 weeks | `getHistoricalAirQualityData` |
| `GET {device}/firmware` | Installed and offered versions and release notes for each component | `getFirmwareUpdateInfoList` |

## Known VeSync requests

### Account and cloud endpoints

| Endpoint | Purpose | Status |
| --- | --- | --- |
| `/globalPlatform/api/accountAuth/v1/authByPWDOrOTM` and `/user/api/accountManage/v1/loginByAuthorizeCode4Vesync` | Sign-in (through pyvesync) | Works |
| `/cloud/v1/deviceManaged/devices` | Device list (through pyvesync) | Works |
| `/cloud/v2/deviceManaged/getFirmwareUpdateInfoList` | Firmware versions and release notes | Verified. [Firmware checks](#firmware-checks). |
| `/cloud/v1/deviceManaged/deviceInfo` | Device details, including firmware component versions | Verified. [Sleep settings](#sleep-settings). |
| `/cloud/v3/deviceManaged/configurationsV3` | Read air-quality alerts and cleaning reminders | Verified. [Notifications](#notifications). |
| `/cloud/v1/deviceManaged/updateDevice` | Write notification settings through `extProperties` | Found in the app. [Notifications](#notifications). |
| `/cloud/v2/deviceManaged/getHistoricalAirQualityData` | 15-minute PM2.5 readings | Works; used |
| `/cloud/v2/deviceManaged/getAirPurifierDailyData` | Daily PM2.5 and purifier runtime | Verified. [Deliberately skipped](#daily-air-quality-and-runtime). |

#### Firmware checks

`POST /cloud/v2/deviceManaged/getFirmwareUpdateInfoList` takes the account request
fields and a `cidList`. The backend requests one purifier, with no preceding status
read. `result.cidFwInfoList` contains one entry per device. Each `firmUpdateInfos`
entry includes `pluginName`, `currentVersion`, `latestVersion`, `isMainFw` and
`releaseNotes`. The tested purifier reports `mainFw` and `mcuFw`. The top-level
`current` and `latest` in the dashboard API refer to the main component. Firmware
installation stays in the official app.

#### Daily air quality and runtime

Send `POST` with the same flat request fields as `getHistoricalAirQualityData`, using
`method: "getAirPurifierDailyData"` and omitting `startTime` and `endTime`. The response
contains `result.data`. Each row includes a local `date` (`YYYY-MM-DD`), `averagePm2p5`,
and `runningTime` with `totalTime` and a `distribution` of `openTime` and `closeTime`
values (`HH:mm`). The tested purifier returned null for the other sensor averages.

We chose to leave this endpoint out. On all 12 days compared, its PM2.5 average matched
the mean of the existing 15-minute readings for the same local day, rounded to the
nearest whole µg/m³. The additional runtime data was outside the owner's needs.

#### Notifications

`POST /cloud/v3/deviceManaged/configurationsV3` with `method: "configurationsV3"` and
`cid` returned the two settings in `result.extension`. The app updates them with
`POST /cloud/v1/deviceManaged/updateDevice`, `method: "updateDevice"`, `cid`,
`configModule` and `extProperties`. It sends the property being changed:

- `airQualityChangeNty` is 0 for off and 1 for on.
- `filterReminderFrequency` has `frequencyType` and `value`. The app offers a weekly
  interval of 2, 3 or 4 weeks, or 0 to turn reminders off.

The dashboard leaves alerts and reminders to the official app.

### Device requests

Device requests go to `/cloud/v2/deviceManaged/bypassV2` with a method name and data.

| Method | Data | Status |
| --- | --- | --- |
| `getPurifierStatus` | `{}` | Works |
| `setSwitch` | `{powerSwitch, switchIdx: 0}` | Works |
| `setPurifierMode` | `{workMode}` | Works for `auto`; Manual is set through `setLevel` |
| `setLevel` | `{levelIdx: 0, manualSpeedLevel, levelType: "wind"}` | Works |
| `setAutoPreference` | `{autoPreferenceType, roomSize}` | Works |
| `setAutoPreference` | `{autoPreference, roomSize}` (pyvesync) | Rejected, code `-1` |
| `setSleepPreference` | Full Sleep settings object | Found in the app. [Sleep settings](#sleep-settings). |
| `setDisplay` | `{screenSwitch}` | Works while light detection is off |
| `setLightDetection` | `{lightDetectionSwitch}` | Works |
| `setChildLock` | `{childLockSwitch}` | Works |
| `getTimerV2` | `{}` | Works |
| `addTimerV2` | `{startAct: [{type: "powerSwitch", num: 0, act: 0}], total}` | Works |
| `addTimerV2` | `{enabled, startAct, tmgEvt: {clkSec}}` (pyvesync) | Rejected, code `11000000` |
| `delTimerV2` | `{id, subDeviceNo: 0}` | Works |
| `getTimer` | `{}` (pyvesync) | Rejected, code `11030000` |
| `getSchedulesV3` | `{index}` | Works. [Schedule format](#schedules). |
| `getSchedulesConfigV3` | `{}` | Works. Returns `awake`, `sleep` and `away` timing defaults. |
| `resetFilter` | `{}` | Not tested live; it would reset the real filter life |

These read requests were probed for schedules, each with `{}` and `{index: 0}`, and all
returned code `-1`: `getSchedule`, `getSchedules`, `getScheduleV2`, `getSchedulesV2`,
`getScheduleList`, `getTimingV2`.

#### Schedules

`getSchedulesV3` returns `total` and `schedules`. Start at `index: 0` and use the
number of entries already received as the next index until the list reaches `total`.
Each fixed-time schedule has `type: 0`, `tmgEvt.clkSec` (seconds after local midnight),
and `repeat` (zero for once, bits 1–7 for Monday–Sunday). Each `startAct` entry has
`type`, `num` and `act`. For channel `num: 0`, `powerSwitch` and `screenSwitch` use 0
and 1, and `workMode` takes a mode string such as `"auto"`.
The app's action serializer puts Manual speed in the work-mode action as
`params: {manualSpeedLevel}`.

The app's V3 schedule editor uses `addScheduleV3` with a schedule object without an ID,
`updScheduleV3` with the full object and its ID, and `delScheduleV3` with `{id}`.
All three returned `{id}` when tested with a disabled temporary schedule. The update
endpoint re-reads the schedule before changing it, so editing its time or repeat days
keeps any existing actions and fields. VeSync's `delLock` protects a schedule from
deletion.
Other schedule types in the app include sunrise or sunset (`type: 1` with `sunEvt`),
away (`2`), awake (`3`) and sleep (`4`). These need live verification on the Vital 100S.

#### Sleep settings

`setSleepPreference` takes the same object as `getPurifierStatus.sleepPreference`,
without a `sleepPreference` wrapper. The app expects an acknowledgment without data.
It sends the whole object even when changing only `sleepPreferenceType` (`default` or
`custom`). Cleaning before bed and the white-noise sleep aid have separate switches,
fan speeds and durations. Speed 0 is Minimum and 1–4 are the usual steps. During sleep,
5 selects Auto. After waking, the purifier either goes to standby or runs in Manual,
Auto or Pet mode. The app limits the preparation stages to 3 hours 59 minutes each
and the sleep stage to 11 hours 59 minutes. VeSync accepted a write changing the saved
sleep duration by one minute while Default was selected, but status still showed the
old duration after 3½ minutes. VeSync accepted restoration and status confirmed the
original settings with Default still selected. Behavior with Custom selected is
unverified on the live device.

The app shows Custom Sleep for the EU Vital 100S when both `mcuFw` is above `1.0.02`
and `mainFw` is above `1.0.01`. It reads those versions at
`result.deviceProp.firmwareInfos` from a flat `POST /cloud/v1/deviceManaged/deviceInfo`
with `method: "deviceInfo"`, `cid` and `subDeviceNo: 0`. The tested device reports
`mcuFw` `1.0.05` and `mainFw` `2.0.00`. The dashboard uses the presence of a usable
`sleepPreference` in status to offer the controls.

### Status fields

`getPurifierStatus` on firmware 2.0.00 reports these fields. The backend maps each to a
`PurifierStatus` field.

| Status field | `PurifierStatus` field |
| --- | --- |
| `powerSwitch` | `power` |
| `workMode` | `mode` |
| `manualSpeedLevel` | `manualSpeed` |
| `fanSpeedLevel` | `fanSpeed` |
| `PM25` | `pm25` |
| `AQLevel` | `airQualityLevel` |
| `filterLifePercent` | `filterLifePercent` |
| `screenSwitch` | `display` |
| `screenState` | `displayLit` |
| `lightDetectionSwitch` | `lightDetection` |
| `environmentLightState` | `ambientLight` |
| `childLockSwitch` | `childLock` |
| `autoPreference.autoPreferenceType` | `autoProfile` |
| `autoPreference.roomSize` | `roomSizeSqft` |
| `timerRemain` | `timer` |
| `efficientModeTimeRemain` | `efficientHighSpeed` |
| `errorCode` | `errorCode` |
| `scheduleCount` | `scheduleCount` |
| `sleepPreference` | `sleepPreference` |

`PurifierStatus` also has `pm1`, `pm10`, `airQualityPercent`, `filterCoverOpen` and
`fanRotateAngle` for firmware that reports `PM1`, `PM10`, `AQPercent`, `filterOpenState`
and `fanRotateAngle`. Firmware 2.0.00 reports none of them.

## Behavior

- **Status lags behind accepted commands.** VeSync can accept a command, and the fan can
  change, while status reads still show the previous setting. The status snapshot has no
  device timestamp and was observed to refresh about every three minutes
  ([measurements](https://github.com/home-assistant/core/issues/192578)). The server
  therefore shows an accepted setting for up to 200 seconds while reads still report the
  previous value. A different new value from VeSync replaces it immediately. During that
  window, an external change back to the previous value can look like an old snapshot.
  `DeviceState.raw` always holds the unmodified response. Auto profile changes took
  30 seconds to 2 minutes to appear.
- **History needs whole hours.** `getHistoricalAirQualityData` rejected ranges that end
  partway through an hour. Hour-aligned Unix timestamps returned 15-minute PM2.5
  readings. Negative values mark missing readings. Longer ranges are requested in
  week-sized windows. How far back VeSync keeps these readings is not verified. On
  2 December 2026, a four-week request returned readings from 20 November 03:00 UTC. The
  earliest reading did not move between two checks about a day apart, so it is probably
  when the purifier started reporting, not a retention limit.
- **Light detection controls the display.** While it is on, `setDisplay` fails with
  code `11017000` ("not supported"). After turning light detection off, the purifier
  can take several seconds to accept display changes.
- **Only Efficient Auto uses the room size.** Other profiles keep the stored room size,
  whatever `setAutoPreference` sends. The room size is in square feet.
- **Firmware revisions differ** in which status fields they report. Fields the backend
  does not recognize appear only in `raw`.

## Coverage limits

| Capability | Coverage |
| --- | --- |
| Advanced schedule types | The APK's shared editor models sunrise, sunset, away, awake and sleep schedules. The model-specific UI options were not established from the APK. The dashboard edits fixed-time schedules and can read, toggle and delete other entries when VeSync allows it. |
| Timer options | The APK's shared timer editor has finer time intervals and configurable expiry actions. Their availability on this model is unverified. The dashboard uses the verified 1–24 hour off timer. |
| Device setup and management | Wi-Fi pairing, renaming, sharing and removal stay in the official app. |
