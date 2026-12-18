# Trade to LC: web frontend

The screens of the Trade to LC application for Emami Agrotech: the workspace for the trade team
(My work, Mailbox, trades, the five steps of each trade, LC register, MIS and reports) and the
admin area (masters, compliance rules, email templates, users and roles, mailbox settings, audit).

## Stack

| Part | Choice |
|---|---|
| Framework | React 19 with TypeScript, built with Vite 7 |
| Styling | Tailwind CSS 4. All colours, type sizes, radii and shadows are tokens in `src/styles/theme.css` |
| Controls | Base UI (headless, accessible): dialog, drawer, menu, popover, select, tabs, switch, checkbox, toast, tooltip, autocomplete |
| Data | TanStack Query over one API interface (`src/api`) |
| Grids and charts | AG Grid Community for the LC register, ECharts for MIS |
| Routing | React Router 7 |

Ant Design is not used (decision D22 in the decisions register).

## Run it

```
npm install
npm run dev
```

Open http://localhost:5173 with the Django backend running on port 8000. To use another backend
address, copy `.env.example` to `.env` and change `VITE_BACKEND_URL`.

The app holds no demo data: it starts empty and shows what the server sends. The dev server forwards `/api` to the backend, so the session cookie and CSRF token work as in
production. Every endpoint and payload is listed in `API_CONTRACT.md`.

To check the screens without a backend, run `npm run dev:test`. It starts the same screens on the
test data in `test/`, with a "Sign in as" menu. The build never includes that folder.

Other commands: `npm run typecheck`, `npm run build` (output in `dist/`), `npm run preview`.

### Why Vite 7 and the Rollup override

Windows application control can block unsigned native modules. On the machine this was built on
it blocked the native Rollup and Rolldown binaries. `package.json` therefore pins Vite 7 and points
`rollup` to `@rollup/wasm-node`, which does the same job in WebAssembly. Builds on Linux CI work
the same way. When the policy allows the native binaries, the override can be removed.

## Folders

| Folder | What is in it |
|---|---|
| `src/styles/theme.css` | Design tokens. Change Emami's brand colours here and only here |
| `src/components/ui` | The UI kit: Button, Card, form controls, Tabs, Table, Dialog, Drawer, Menu, Toast, badges, states |
| `src/components/layout` | App shell: sidebar, top bar with search and notifications, page header, sticky action bar |
| `src/api` | `types.ts` (data shapes), `contract.ts` (the API and the trade actions), `live.ts`, `index.ts` (query hooks) |
| `test` | Test data and the entry for `npm run dev:test`. Not part of the app or its build |
| `src/features/home` | My work |
| `src/features/mailbox` | Mailbox with reading pane |
| `src/features/trades` | Trade list, step queues and the trade workspace (`workspace/Step1` to `Step5`, `Timeline`) |
| `src/features/lcs` | LC register |
| `src/features/mis` | MIS and reports (step 6) |
| `src/features/admin` | Admin screens |

## Brand swap

When Emami's brand guidelines arrive:

1. Change the `--color-brand-*` ramp and, if needed, `--color-nav*` in `src/styles/theme.css`.
2. If Emami uses another typeface, replace the two `@fontsource` imports and `--font-sans`.
3. Replace the square and two text lines in `src/components/layout/BrandMark.tsx` with the logo file.

No screen file needs to change.

## How the screens behave

1. Every step ends in a sticky action bar: what is still open on the left, the decision on the right.
   The main button stays disabled until the step is complete, and says why.
2. Decisions that are hard to take back (reject, reopen, lock without every quote) ask for
   confirmation and, where the log needs it, a reason.
3. Approvals show a message with Undo for a few seconds.
4. Every email the system sends opens in a drawer first, where the user can change it.
5. Loading shows skeletons, failures show a message with Try again, and empty lists say what to do.
6. Switching steps or tabs keeps the scroll position. The selected step is in the URL.
7. Below 1024 px the sidebar becomes a drawer. Below 768 px tables turn into cards.
8. Press `/` to search trades, contracts, LC numbers, vessels and suppliers from any screen.
