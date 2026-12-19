# Levoit

A self-hosted dashboard for a Levoit Vital 100S purifier (`LAP-V102S`) on a VeSync
account. It controls the purifier and shows PM2.5 in µg/m³, including cloud history.

![The Purifier page: PM2.5 reading, fan, panel, timer, schedule and sleep controls](docs/images/dashboard.png)

No verified local (LAN) control exists for the stock purifier, so the server talks to
VeSync's cloud, as the official app does.

## Layout

| Directory | Contents |
| --- | --- |
| [`backend/`](backend/README.md) | Python API server. It holds the VeSync session and serves the purifier state to every client. |
| [`frontend/`](frontend/README.md) | React app, installed as a PWA on phones and PCs. |

One server serves every client, so a phone and a PC see the same state, including
commands that VeSync accepted but does not report yet. The server is meant to be reached
over a private network such as Tailscale. It has no login of its own.

[`docs/deployment.md`](docs/deployment.md) describes the Docker images and how they are
deployed with Coolify.

## Development

Git hooks run through [lefthook](https://lefthook.dev). Install them once:

```sh
lefthook install
```

The Tkinter desktop app that preceded this project is tagged `tkinter-final`.
