# Frontend

The website: React, TypeScript, Vite, Tailwind CSS, React Router, Axios, TanStack Query and Recharts.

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
    account.ts, resumes.ts, jobs.ts, matches.ts, interviews.ts   Hooks used by the pages
  auth/               Login state, token storage and protected routes
  components/         Reusable parts: layout, buttons, fields, dialog, charts
  pages/              One file for each page
  utils/              Validation, formatting, gap counting and unsent answers
  test/               Test set-up, a pretend API and invented records
e2e/                  Browser tests against the real backend
```

A page calls a hook such as `useResumes()`, which returns `data`, `error` and `isPending`. The page shows one of those three states. Pages never call Axios themselves.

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

`npm test` uses a pretend API. `npm run test:e2e` needs Google Chrome, the Docker containers and Ollama with `qwen3:8b`. It starts its own server, worker and website on other ports, uses a separate Redis database and upload folder, and removes its test accounts afterwards. If it is stopped halfway, the next run removes them.

To test a site that is already running, such as the [Docker version](../docs/deployment.md), set `E2E_SITE` to its address. Its test accounts are not removed. Logins stay limited to 10 a minute, so run one file at a time.

To take pictures of every page with invented data:

```powershell
$env:SCREENSHOT_DIR = "C:\path\to\folder"; npm run test:e2e -- -g screenshots; Remove-Item Env:SCREENSHOT_DIR
```

## Limits

- The choice lists for comparing show the newest 100 resumes and jobs.
- Logging in and refreshing share one limit of 10 a minute, and each page reload refreshes once. After too many quick reloads the site asks you to wait; you stay logged in.
- Jobs cannot be edited. Delete the job and add it again.
- The website is in English only.
