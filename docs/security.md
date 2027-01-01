# Security

How the platform protects accounts and resumes, and what it does not protect against.

## Settings

`DEBUG` is off unless `.env` turns it on. Without it the app assumes it is public (`PRODUCTION`), and `config/production.py` stops the start if `DEBUG` is on, `SECRET_KEY` is missing or weak, a wildcard is used for hosts or CORS, or the database has no private password. The message names every problem but never shows a value.

| Setting | Development | Production |
|---|---|---|
| `ALLOWED_HOSTS` | This computer | Required, exact names |
| Other websites (CORS) | None | None, unless listed in `CORS_ALLOWED_ORIGINS` |
| HTTPS redirect, secure cookies, HSTS | Off | On; `HTTPS=False` is only for a trial on your own computer |
| `/admin/` and API docs | On | Off (`ENABLE_ADMIN`, `ENABLE_API_DOCS`) |

Secrets live in `.env` files, which Git ignores.

## Accounts

- Requests carry a signed token in a header, not a cookie. Another website therefore cannot act for a logged-in person, and CSRF protection is needed only by the admin site.
- Logging out cancels that login. Access that is already open ends within 30 minutes. If Redis loses its data, a cancelled login could be used again until it is a day old.
- A password change, a disabled account and a deleted account all end every session at once.
- A link for a new password works once and for one hour. Asking for one gives the same answer for every address, so nobody learns who has an account from it. One account gets at most one such email in five minutes.
- An address is confirmed with a link, which takes a click because some mail programs open links by themselves. Without it the account works, but cannot apply for a job. Accounts from before this check count as confirmed.
- Emails leave out the person's name, so nobody can use the site to send their own text to a stranger. Their links use `SITE_URL`, never the address in a request.
- One address may log in 10 times a minute. One account may have 20 wrong passwords an hour, from any address. After that even the right password must wait, so a stranger could lock someone out for up to an hour. Choosing a new password with a link ends that wait.
- Every query is limited to the caller's own records and the shared jobs. Administrators can also add, change and close shared jobs. They cannot see anybody's private jobs, or resumes and results that were not sent with an application.
- An application gives every administrator the applicant's name, email, the chosen resume as text, its match score and the score of the latest finished practice interview for that job, but not the answers. The apply page lists this before anything is sent. Withdrawing, or deleting the resume or account, ends the access at once. What an administrator has copied elsewhere is outside the platform. Who opened an application is not recorded.
- Nobody can become an administrator through the website or the API. That needs `manage.py createsuperuser` on the server.

## Privacy

The [privacy page](../frontend/src/pages/PrivacyPage.tsx) tells people what is kept, who sees it and for how long. It describes this code, so a change to what is stored, logged, sent or shown to administrators needs a change there too. Registering requires ticking a box that agrees to it and to the terms, and states an age of 18 or older. The website checks the box; the API does not ask for it, and the time of agreeing is the time of registering.

## Uploads

- At most 5 MB. The website's nginx and Django refuse a larger request before reading it.
- The type comes from the content, never from the name. Files get random names, and no address serves them.
- `ai/parsing/isolated.py` reads each file in a separate process that stops after 30 seconds and receives no passwords. On Linux it may use 1 GB of memory; Windows has no such limit.
- Unpacked text is limited to 10 MB for each PDF stream and for all of a DOCX's text.

## Requests, errors and logs

- One user may send 240 requests a minute, and expensive actions have [lower limits](api.md#rate-limits). Requests with a wrong token are refused before they are counted. They cost no database query.
- Requests other than uploads may be 1 MB. Malformed ones get a 4xx answer.
- Unexpected errors return a general message. Logs leave out email addresses, passwords in URLs and the row values that PostgreSQL adds to errors.
- Emails about errors go only to `ALERT_EMAIL`. They name the type of error and the line of code, never its text.
- API answers are not cached and may not load anything. The website's Content Security Policy allows only its own files.

## Services

- The development database and Redis accept connections from this computer only.
- In production they are on a private Docker network with passwords. The app's database user owns only its own database.
- Database queries stop after 30 seconds. On Linux, tasks stop after 5 minutes, or 7.5 for interviews (longer with a higher `OLLAMA_TIMEOUT`). Resumes and jobs that are still unfinished after 15 minutes are shown as failed, whichever step stopped.
- Ollama has no login of its own. Keep it on `127.0.0.1` or a private network. The app ignores proxy settings when calling it, so resume text cannot leave through one.

## Known risks

- **Token in the browser.** A script injected into the page could read the refresh token and use it until the person logs out, or for up to a day. Closing the tab without logging out does not cancel it. The Content Security Policy makes this unlikely. An `HttpOnly` cookie would prevent reading it, but needs CSRF protection and a different login flow.
- **Registration shows whether an address has an account.** Hiding it would mean that people who forgot about their account get no clear answer. The limit is 10 attempts an hour from one address.
- **Email is the key to an account.** Whoever can read a person's mail can choose a new password here. There is no second factor.
- **Old development password.** An earlier password of the local database is still in this repository's history. It was replaced and no longer works. If your database is older than that, [change its password](deployment.md#change-the-development-database-password).
- **Backups** contain resumes. They are encrypted with a key that the server cannot open them with, so a stolen backup is useless without your private key. Whoever takes over the server itself can still read the live data, and could delete the backups there, which is why they need a copy elsewhere. Deleted data stays in backups until those are deleted, by default after 14 days.

## Automatic checks

GitHub runs these on every pull request, and the package check also every Monday:

- `tests.yml` runs the backend and website tests.
- `dependencies.yml` compares every Python and website package, also the indirect ones, with the lists of known vulnerabilities (`pip-audit` and `npm audit`).
- `docker.yml` builds both images, starts the whole Docker version and opens it. Nothing is published.

To check the packages yourself, run `npm audit` in `frontend/`. For Python, install `pip-audit` in a separate virtual environment and run `pip-audit -r requirements.txt` in `backend/`.
