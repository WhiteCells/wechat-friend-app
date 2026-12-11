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

## Tests

```bash
npm test
npm run lint
npm run build
```
