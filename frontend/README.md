# Frontend

React single-page app for the purifier dashboard, meant to be installed as a PWA on phones
and PCs. It talks only to the [backend](../backend/README.md).

The stack and tooling follow the Optia Vision Trainer frontend: React Router in SPA mode,
Vite, TypeScript 7, TanStack Query, openapi-fetch, Tailwind CSS with daisyUI, Oxlint,
Oxfmt and Knip.

## Run

Requires Node.js 26 and pnpm 12. Start the backend first, then:

```sh
pnpm install
pnpm dev
```

The app is at <http://localhost:8766>. Vite forwards `/api` to the backend at
`http://127.0.0.1:8765`; set `LEVOIT_API_URL` to use another address. The dev server also
listens on the network, so a phone on the same network or tailnet can open it.

## Verify

```sh
pnpm check
```

This runs React Router type generation, `tsc`, Oxlint (with type information) and Knip.
The Git hooks also format staged files with Oxfmt.

## API types

`generated/api/schema.ts` is generated from [`../backend/openapi.json`](../backend/openapi.json).
After the backend's API changes, regenerate it and commit it with the change:

```sh
pnpm api:sync
```

A Git hook fails while the committed types do not match the OpenAPI document.

Call the API through `apiClient` wrapped in `unwrap()` from `app/shared/api/client.ts`.
`unwrap` turns every failed request into an `ApiRequestError`, which is registered as the
error type of all queries and mutations. Its message is safe to show to the user.

## Installing as an app

`public/manifest.webmanifest` makes the app installable. Browsers install it as a
standalone app only from a secure origin: HTTPS, or `localhost`. Over a plain `http://`
address the phone can only add a home-screen shortcut.

The PNG icons are rendered from `public/icon.svg` and `public/icon-maskable.svg`. The
maskable one keeps the mark inside the area Android may crop to a circle. Re-render the
PNGs at the same sizes after changing either SVG.
