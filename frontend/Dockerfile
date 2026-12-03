# syntax=docker/dockerfile:1

# Build: compile the single-page app into static files.
FROM node:26-slim AS build
# Corepack installs the pnpm version pinned in package.json's packageManager.
RUN npm install --global corepack@latest && corepack enable
ENV COREPACK_ENABLE_DOWNLOAD_PROMPT=0
WORKDIR /app
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
RUN --mount=type=cache,target=/root/.local/share/pnpm/store \
    pnpm install --frozen-lockfile
COPY . .
RUN pnpm build

# Runtime: Caddy serves the files and forwards /api to the backend.
FROM caddy:2-alpine
ARG APP_UID=10001
# Caddy needs no privileged port, so drop its bind capability: a binary with file
# capabilities cannot start under no-new-privileges.
RUN apk add --no-cache libcap \
    && setcap -r /usr/bin/caddy \
    && apk del libcap \
    && chown -R "$APP_UID:$APP_UID" /config /data
COPY Caddyfile /etc/caddy/Caddyfile
COPY --from=build /app/build/client /srv
ENV PORT=8080 \
    LEVOIT_API_UPSTREAM=vital-100s-backend:8765
USER $APP_UID:$APP_UID
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 \
    CMD wget -q --spider "http://127.0.0.1:${PORT}/" || exit 1
