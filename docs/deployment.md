# Deployment

The app runs as two [Coolify](https://coolify.io) applications built from this repository,
each from its own Dockerfile. Deployments are manual.

```text
browser ──HTTPS──▶ Coolify proxy ──▶ frontend :8080 ──/api──▶ backend :8765
                   (TLS)             Caddy: app + proxy       FastAPI, session in /data
```

Only the frontend has a domain. The backend is reachable only inside the Docker network,
through the frontend's `/api` proxy, which also carries the live status stream.

## Images

| Image | Base | Runs as | Notes |
| --- | --- | --- | --- |
| [`backend/Dockerfile`](../backend/Dockerfile) | `python:3.14-slim` | `10001:10001` | Dependencies come from `uv.lock`. |
| [`frontend/Dockerfile`](../frontend/Dockerfile) | `caddy:2-alpine` | `10001:10001` | Serves the built app; [`Caddyfile`](../frontend/Caddyfile) holds the routing. |

Each image has a Docker health check: the backend calls `/api/health`, the frontend
fetches `/`. Both work with a read-only root file system and `no-new-privileges`.

The frontend resolves the backend's name on each new connection, so redeploying the
backend alone does not require restarting the frontend.

## Coolify settings

Set these on both applications:

- Source: this repository, branch `main`.
- Build pack: Dockerfile, with the Dockerfile location `/Dockerfile`.
- Ports mappings: empty. Coolify's proxy reaches the containers over the Docker network.
- Auto deploy: off. Deploy with the Deploy button.
- Both applications on the same server and destination, so they share a Docker network.

### Backend

| Setting | Value |
| --- | --- |
| Base directory | `/backend` |
| Ports exposes | `8765` |
| Domains | none |
| Persistent storage | the existing volume, mounted at `/data` |
| Health check | off in Coolify. The image's own check covers it. |

The container must be reachable as `vital-100s-backend`, as it is now. If its name
changes, set `LEVOIT_API_UPSTREAM` on the frontend to match.

The volume must be owned by `10001:10001`. The backend restricts `/data` to that user
on start-up and fails if it cannot write there. To fix a volume's ownership:

```sh
docker run --rm -v <volume>:/data alpine chown -R 10001:10001 /data
```

Coolify's own health check runs `curl` or `wget` inside the container, and the backend
image has neither, so turning it on would mark the backend unhealthy.

Environment variables, all optional (see the [backend settings](../backend/README.md#run)):

| Variable | Image default |
| --- | --- |
| `LEVOIT_TIME_ZONE` | `Europe/Prague` |

The image sets `LEVOIT_HOST=0.0.0.0`, `LEVOIT_PORT=8765` and `LEVOIT_DATA_DIR=/data`. Do
not override them: the exposed port, health check and volume depend on them.

### Frontend

| Setting | Value |
| --- | --- |
| Base directory | `/frontend` |
| Ports exposes | `8080` |
| Domains | `https://air.matejpesl.cz` |
| Persistent storage | none |
| Health check | Coolify's check may stay off, or use path `/` on port `8080`. |

Environment variables, all optional:

| Variable | Image default | Purpose |
| --- | --- | --- |
| `LEVOIT_API_UPSTREAM` | `vital-100s-backend:8765` | Backend address that `/api` is forwarded to. |

## Deploying a change

When a change touches the API, deploy the backend first, then the frontend. Otherwise
the order does not matter.

The hashed files under `/assets` are cached for a year; every other file must be
revalidated, so an installed PWA picks up a new deployment on its next load.

## Building locally

```sh
docker build -t levoit-backend backend
docker build -t levoit-frontend frontend
```
