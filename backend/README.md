# Backend

FastAPI server for the Vital 100S. It uses [pyvesync](https://github.com/webdjoe/pyvesync)
with the same VeSync email and password as the official app.

## Run

```sh
uv run levoit
```

Interactive API docs are at <http://127.0.0.1:8765/docs>. Settings come from
environment variables:

| Variable | Default | Purpose |
| --- | --- | --- |
| `LEVOIT_HOST` | `127.0.0.1` | Address to listen on. |
| `LEVOIT_PORT` | `8765` | Port to listen on. |
| `LEVOIT_DATA_DIR` | `.data` | Holds the saved VeSync session. |
| `LEVOIT_TIME_ZONE` | `Europe/Prague` | Time zone VeSync uses for timers and history. |

## Verify

```sh
uv run ruff check
uv run ty check
uv run pytest
```

## Sign-in

`POST /api/session` signs in and saves the VeSync token in the data directory, so the
session survives restarts. The password is never written to disk. It stays in memory so
pyvesync can renew a rejected token. After a restart, only the token is available: when
VeSync rejects it, the session ends and the client has to sign in again. How long
VeSync tokens last is not known.

## API contract

The API is described by [`openapi.json`](openapi.json), which the frontend generates its
types from. After changing the API, regenerate it and commit the result:

```sh
uv run python -m levoit.openapi
```

A test fails while the committed document is out of date.

The document is OpenAPI 3.1. The status stream (`/api/devices/{deviceId}/events`) is
described with OpenAPI 3.2's `itemSchema`, which openapi-typescript does not read, so the
stream's response type generates as `unknown`. Each event's data is a JSON `DeviceState`,
which is generated as a named schema.

## VeSync behavior

These observations come from a Vital 100S on VeSync's EU service.

- **Status lags behind accepted commands.** VeSync can accept a command, and the fan can
  change, while status reads still show the previous setting. The status snapshot has no
  device timestamp and was observed to refresh about every three minutes
  ([measurements](https://github.com/home-assistant/core/issues/192578)). The server
  therefore shows an accepted setting for up to 200 seconds while reads still report the
  previous value. A different new value from VeSync replaces it immediately. During that
  window, an external change back to the previous value can look like an old snapshot.
  `DeviceState.raw` always holds the unmodified response.
- **History needs whole hours.** `getHistoricalAirQualityData` rejected ranges that end
  partway through an hour. Hour-aligned Unix timestamps returned 15-minute PM2.5
  readings. Negative values mark missing readings. Longer ranges are requested in
  week-sized windows. How far back VeSync keeps these readings is not verified. On
  2 December 2026, a four-week request returned readings from 20 November 03:00 UTC. The
  earliest reading did not move between two checks about a day apart, so it is probably
  when the purifier started reporting, not a retention limit.
- **Daily averages** are available separately through `getAirPurifierDailyData`. The
  15-minute history shows better when air quality changes.
- **Light detection controls the display.** While it is on, `setDisplay` fails with
  code `11017000` ("not supported"). After turning light detection off, the purifier
  can take several seconds to accept display changes.
- **Timers need the V2 requests.** Firmware 2.0.00 rejects pyvesync's timer requests
  for this model: `getTimer` (`11030000`) and `addTimerV2` with a `tmgEvt` payload
  (`11000000`). `getTimerV2`, `addTimerV2` with `startAct` and `total`, and `delTimerV2`
  with the listed ID work.
- **Auto preferences need `autoPreferenceType`.** Firmware 2.0.00 rejects pyvesync's
  `setAutoPreference` payload (`autoPreference`) with code `-1`, and accepts
  `{autoPreferenceType, roomSize}`. The room size is in square feet. Only Efficient
  Auto stores it; other profiles keep the stored size whatever the request sends.
  Status confirmed profile changes after 30 seconds to 2 minutes.
- **Firmware revisions differ** in which status fields they report. Fields the server
  does not recognize appear only in `raw`.
- The official app is still needed for recurring schedules and firmware installation.
