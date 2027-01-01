# Frontend

The website: React, TypeScript, Vite, Tailwind CSS, React Router, Axios and TanStack Query. Icons come from Lucide. The fonts, Inter and Schibsted Grotesk, are served by the site itself.

## Run

Needs Node.js 22.22 or newer, and the backend server and worker from the [main README](../README.md).

```powershell
npm ci
npm run dev
```

Open `http://localhost:5173`. Requests to `/api` are passed on to `http://127.0.0.1:8000`; set the `API_URL` environment variable to use another address.

## Structure

```text
src/
  main.tsx, App.tsx   Start-up and the list of routes
  api/                Everything that talks to the backend
    types.ts          The shape of every API answer
    client.ts         Axios, tokens and the shared refresh
    errors.ts         Turns any failure into one ApiError
    polling.ts        When to ask for a status again
    account.ts, resumes.ts, jobs.ts, matches.ts, interviews.ts, practice.ts, applications.ts, adminJobs.ts   Hooks used by the pages
  auth/               Login state, token storage and protected routes
  components/         Reusable parts: layout, buttons, fields, dialog, messages, score rings and bars
  styles/             Fonts, and the colours of the light and dark theme
  pages/              One file for each page
  utils/              Validation, formatting, theme, dashboard figures, gap counting and unsent answers
  test/               Test set-up, a pretend API and invented records
public/theme.js       Sets the chosen theme before the page is drawn
e2e/                  Browser tests against the real backend
```

A page calls a hook such as `useResumes()`, which returns `data`, `error` and `isPending`. The page shows one of those three states. Pages never call Axios themselves.

## Design

- **Colours have names, not values.** `styles/theme.css` defines names such as `paper`, `ink` and `pine` for both themes. Components use `bg-paper` or `text-ink`, so the dark theme needs no extra classes.
- **Each colour has one meaning.** Green: found, or the main action. Copper: missing. Blue: information. Yellow marker: words quoted from a resume or an answer. Meaning is always written in words or shown by an icon as well.
- **The theme** is light until the person chooses dark. The choice is kept in `localStorage`, only in that browser.
- **`theme.js` is a separate file** because the Content Security Policy does not allow scripts inside the page.
- **Motion** is short and stops when the system asks for reduced motion.
- **Pages:** `/` is the public first page. A person who is logged in goes to `/dashboard`, and an administrator goes on to `/admin/jobs`. The two have different menus. `/reset-password` and `/confirm-email` are opened from emails, logged in or not. `/privacy` and `/terms` are open to everybody; the name and address in them come from `VITE_SITE_OWNER` and `VITE_CONTACT_EMAIL`, set when the site is built. `/matches` and `/gaps` share one menu item and have tabs. An open interview (`/interviews/:id`) or practice test (`/practice/:id`) has its own frame without the menu. `/admin/jobs`, `/admin/applications` and `/admin/questions` show "Page not found" to everybody but an administrator.

## How a login works

1. Logging in returns two tokens. `auth/session.ts` keeps the access token in memory and the refresh token in `sessionStorage`.
2. `api/client.ts` adds the access token to each request.
3. When the server answers 401, the client gets a new access token once and sends the request again. Requests that fail at the same moment wait for the same refresh.
4. If the refresh token is refused too, the session ends, loaded data is cleared and the login page opens. A network problem or rate limit does not end the session.

The [architecture document](../docs/architecture.md#frontend) covers the remaining risk of this design.

## TypeScript used here

TypeScript is JavaScript with types that are checked before the code runs. `strict` is on.

| Idea | Example | Meaning |
|---|---|---|
| Interface | `interface Job { title: string }` | The fields an object must have |
| Union | `status: "PENDING" \| "FAILED"` | Only these values; a typing mistake is an error |
| `null` in a type | `overall_score: number \| null` | The code must handle "not assessed" before using the number |
| Generic | `Page<Job>` | A page whose `results` are jobs. The same `Page` works for resumes |
| `extends` | `interface Job extends Processing` | A job has every field of `Processing`, and more |
| `unknown` | `const body: unknown` | We do not know the type, so it must be checked before use. Safer than `any` |
| `Pick` | `Pick<Profile, "first_name">` | A type with only the named fields of another |

Types disappear when the code is built. They describe what the API should send, but do not check it at run time.

## Tests

```powershell
npm run typecheck
npm run lint
npm test
npm run build
npm run test:e2e
```

`npm test` uses a pretend API. `npm run test:e2e` needs Google Chrome, the Docker containers, the starter data (`load_skills` and `load_questions`) and Ollama with `qwen3:8b`. It starts its own server, worker and website on other ports, uses a separate Redis database and upload folder, saves emails as files instead of sending them, and removes its test accounts afterwards. If it is stopped halfway, the next run removes them.

To test a site that is already running, such as the [Docker version](../docs/deployment.md), set `E2E_SITE` to its address, and `E2E_ADMIN_EMAIL` and `E2E_ADMIN_PASSWORD` to an administrator account there. The jobs it adds stay on that site. Its test accounts are not removed. The limits of 10 logins a minute and 10 new accounts an hour still apply, so run one test at a time with `-g` and wait a minute between them. Tests that need an email are skipped there.

To take pictures of every page with invented data:

```powershell
$env:SCREENSHOT_DIR = "C:\path\to\folder"; npm run test:e2e -- -g screenshots; Remove-Item Env:SCREENSHOT_DIR
```

## Limits

- The choice lists for comparing show the newest 100 resumes and jobs.
- Each page reload refreshes the login once, and one address may do that 60 times a minute. After too many quick reloads the site asks you to wait; you stay logged in.
- The website is in English only.
