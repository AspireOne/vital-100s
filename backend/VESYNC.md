# VeSync coverage

What the backend exposes, what VeSync's cloud is known to offer for the Vital 100S, and
what is still missing.

> [!NOTE]
> This list is incomplete. It comes from pyvesync, from requests probed against a
> `LAP-V102S-WEU` on firmware 2.0.00 and VeSync's EU service (November–December 2026),
> and from the purifier's status response. A complete list needs the official Android
> app to be decompiled, and the request names and payloads it uses to be probed.
> Probe read requests first: a write request with a guessed name or payload can change
> the purifier's settings.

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
| `PUT {device}/display` | Display lights | `setDisplay` |
| `PUT {device}/light-detection` | Light detection | `setLightDetection` |
| `PUT {device}/child-lock` | Panel lock | `setChildLock` |
| `POST {device}/timer` | Start an off timer of 1–24 hours | `getTimerV2`, `addTimerV2` |
| `DELETE {device}/timer` | Cancel the off timer | `getTimerV2`, `delTimerV2` |
| `POST {device}/filter-reset` | Set filter life to 100% | `resetFilter` |
| `GET {device}/history` | 15-minute PM2.5 readings, up to 4 weeks | `getHistoricalAirQualityData` |
| `GET {device}/firmware` | Installed and latest firmware versions | Firmware list |

## Known VeSync requests

### Account and cloud endpoints

| Endpoint | Purpose | Status |
| --- | --- | --- |
| `/globalPlatform/api/accountAuth/v1/authByPWDOrOTM` and `/user/api/accountManage/v1/loginByAuthorizeCode4Vesync` | Sign-in (through pyvesync) | Works |
| `/cloud/v1/deviceManaged/devices` | Device list (through pyvesync) | Works |
| `/cloud/v2/deviceManaged/getFirmwareUpdateInfoList` | Firmware versions (through pyvesync) | Works |
| `/cloud/v2/deviceManaged/getHistoricalAirQualityData` | 15-minute PM2.5 readings | Works; used |
| `getAirPurifierDailyData` | Daily PM2.5 averages | Worked in an earlier probe; not used, and its request is not recorded here |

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
| `setDisplay` | `{screenSwitch}` | Works while light detection is off |
| `setLightDetection` | `{lightDetectionSwitch}` | Works |
| `setChildLock` | `{childLockSwitch}` | Works |
| `getTimerV2` | `{}` | Works |
| `addTimerV2` | `{startAct: [{type: "powerSwitch", num: 0, act: 0}], total}` | Works |
| `addTimerV2` | `{enabled, startAct, tmgEvt: {clkSec}}` (pyvesync) | Rejected, code `11000000` |
| `delTimerV2` | `{id, subDeviceNo: 0}` | Works |
| `getTimer` | `{}` (pyvesync) | Rejected, code `11030000` |
| `resetFilter` | `{}` | Not tested live; it would reset the real filter life |

These read requests were probed for schedules, each with `{}` and `{index: 0}`, and all
returned code `-1`: `getSchedule`, `getSchedules`, `getScheduleV2`, `getSchedulesV2`,
`getScheduleList`, `getTimingV2`.

### Status fields

`getPurifierStatus` on firmware 2.0.00 reports these fields. The backend maps each to a
`PurifierStatus` field, except `sleepPreference`, which appears only in `DeviceState.raw`.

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
| `sleepPreference` | Raw only: cleaning before bed, white-noise sleep aid, speed and duration during sleep, and power, mode and speed after waking |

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

## Missing

| Capability | Known so far | Needed |
| --- | --- | --- |
| Schedules | Status reports only `scheduleCount`. | Request names and payloads from the app. |
| Sleep mode settings | Read from `sleepPreference`, shown only in `raw`. | The write request from the app; then typed fields and an endpoint. |
| Daily PM2.5 averages | `getAirPurifierDailyData` worked in an earlier probe. | Record its request, then add an endpoint if trends beyond 4 weeks are wanted. |
| Firmware installation | Only the version check is available. | The app's update request. Installing remotely may be unwise. |
| Device setup and management | Wi-Fi pairing, renaming, sharing and removal happen in the app. | Not planned. |
| Other app features | Not inventoried. | Decompiling the app. |
