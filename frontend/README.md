# Frontend

React 19 + TypeScript + Vite administrator console for the machine activation
service, using the **Astryx** design system (`@astryxdesign/core` 0.7.22,
neutral theme).

```bash
npm install
npm run dev
```

The Vite dev server proxies `/api` to `http://127.0.0.1:8000`. To point the
frontend at another API origin, copy `.env.example` to `.env.local` and update
`VITE_API_BASE_URL`.

## Astryx UI

All administrator screens are built with Astryx components:

- Login
- AppShell side navigation and responsive page header
- Dashboard, activation-code table and device table
- Activation-code operations: copy, disable, and re-enable
- Device operations: unbind and allow the device to rebind previous codes
- Create-code and device action dialogs
- Loading, error, empty states and 404 page
- Light/dark mode toggle on the login page and application header, persisted in
  `localStorage` and initially following the system color scheme
- Theme changes cross-fade with the native View Transition API and switch
  instantly when `prefers-reduced-motion: reduce` is set
- Non-blocking page transitions using Astryx motion tokens, with
  `prefers-reduced-motion` support

## Performance

Route chunks are prefetched after login, and list responses are warmed in the
background. `usePolling` keeps a stale-while-revalidate cache so returning to a
page shows its last data immediately while a fresh request runs. The cache is
cleared on logout.

There is no project-authored CSS: base styles and theme CSS come from Astryx.
The project agent skill is generated at
`.agents/skills/astryx-project/SKILL.md`.

```bash
npx astryx doctor --built src
```

## Docker

The root-level `compose.yml` builds this app with `frontend/Dockerfile`: a Node
stage runs `npm ci --include=dev` and `npm run build`, then an `nginx:1.27-alpine`
stage serves `dist/` with `nginx.conf`. The browser default is
`VITE_API_BASE_URL=/api/v1`, injected as a build argument — it is baked into the
bundle, so changing it requires `docker compose up -d --build frontend`.

| Location | Behaviour |
| --- | --- |
| `/` | SPA fallback to `index.html` (`Cache-Control: no-store` for the entry document) |
| `/api/` | Reverse proxy to `http://backend:8000`, resolved through Docker DNS at request time |
| `/healthz` | Plain-text `ok`, used by the container healthcheck |
| `*.css/js/woff2/img` | 7-day immutable cache |
| headers | `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `server_tokens off` |

The proxy target is resolved per request with `resolver 127.0.0.11`, so a restarted
`backend` container that gets a new IP does not require restarting Nginx. Requests
inherit `X-Forwarded-For` / `X-Forwarded-Proto`, which uvicorn trusts because the
backend runs with `--proxy-headers`.

```powershell
# from the repository root
docker compose up -d --build frontend
docker compose logs -f frontend
```

`node_modules`, `dist`, `.env*`, `.agents` and `.claude` are excluded from the build
context via `.dockerignore`; `npm ci` uses the committed `package-lock.json`.

## Tests

```bash
npm test
npm run lint
npm run build
```
