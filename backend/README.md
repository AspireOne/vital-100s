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

The document is OpenAPI 3.1, because openapi-typescript does not support 3.2. FastAPI
describes event streams with 3.2's `itemSchema`, so the app replaces it: the status stream
(`/api/devices/{deviceId}/events`) is described as text, and its description says that
each event's data is a JSON `DeviceState`.

## VeSync

[`VESYNC.md`](VESYNC.md) lists what the backend exposes, the VeSync requests it relies on,
their observed behavior, and what is still missing.
