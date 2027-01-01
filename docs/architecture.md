# Architecture

The platform is a **Django modular monolith**. Celery runs slow AI work in the background, using the same codebase.

```mermaid
flowchart LR
    UI[React frontend] -->|REST + JWT| API[Django / DRF]
    API --> DB[(PostgreSQL 16 + pgvector)]
    API --> Media[Local MEDIA_ROOT]
    API -->|enqueue| Redis[(Redis)]
    Redis --> Worker[Celery worker]
    Worker --> AI[backend/ai]
    Worker --> DB
    Worker --> Media
    AI -->|HTTP| Ollama[Ollama / Qwen3]
```

## Boundaries

- `backend/apps/` holds the domain apps. They own all database access, API endpoints and Celery tasks.
- `backend/ai/` holds parsing, skill matching, job reading, scoring, interview, embedding and LLM code. It never imports Django. Callers pass in plain data and configuration, and get plain data back.
- `backend/core/` holds shared base models and API behaviour: errors, paging and rate limits.
- `frontend/` is a separate React application that uses only the public API.

## Decisions

| Decision | Reason |
|---|---|
| No FastAPI microservices | One deployable unit is simpler to build, test and run |
| Local `MEDIA_ROOT`, no MinIO | Enough for the MVP. Uploads are private and must not be served directly |
| Status polling, no WebSockets | Background jobs are short; clients poll the record's status |
| Embeddings on CPU | MiniLM is small, so GPU memory stays free for Ollama |
| Local LLM through Ollama | No API cost, and resumes stay on the machine |

## API

Endpoints are described in [api.md](api.md). Views are thin: they check input, call a service in the same app and turn its errors into responses.

- **Login by default.** `IsAuthenticated` is the default permission, so a new endpoint is private unless its view says otherwise.
- **Ownership** is part of every query, so another user's object is a 404 and its existence is not revealed.
- **Errors** share one handler in `core/api.py`. Unexpected ones are logged and return a generic message, even with `DEBUG` on. In production `core/alerts.py` also emails them to the owner, and `core/watch.py` reports parts that stopped.
- **Rate limits** use Redis so that all server processes share them.
- **Emails are usernames.** The model's email column is not unique, but its username column is. Storing the lower-case email there lets the database reject duplicates without a migration. An account made with `createsuperuser` can use the API only if its username is its email in lower case.
- **Password changes** end every session. Tokens carry a hash of the password hash (`CHECK_REVOKE_TOKEN`), so no token list is stored. The library does not check it on refresh, so `RefreshSerializer` does.
- **Logging out** cancels the refresh token. Its random id is kept in Redis until the token would have expired (`apps/accounts/sessions.py`), so nothing has to be cleaned up. Refresh tokens are not replaced at each renewal, because two tabs can share one login and would log each other out.
- **Links in emails** store nothing in the database except `email_verified_at`, the time an address was confirmed. Both links carry a signed token (`apps/accounts/emails.py`). The one for a new password is Django's own: it contains a hash of the current password hash, so it stops working once it is used. The token comes after a `#`, which browsers do not send, so it is not in the web server's log. Celery sends the emails and tries again if the mail server fails; it gets only the account's id, and makes the token itself, so no token waits in Redis.
- **Deleting** erases for good (`core/deletion.py`). The rows go in one transaction, and the file only after it succeeds. Background tasks change a record only if it still exists, so a deleted item cannot come back.

[security.md](security.md) describes the protections and remaining risks, and [deployment.md](deployment.md) the Docker version.

## Frontend

React and TypeScript, described in [frontend/README.md](../frontend/README.md).

- **One origin.** The browser talks only to the website, which passes `/api` on to Django. The frontend therefore needs no CORS settings.
- **Server data** lives in TanStack Query, not in a second store. Its cache is cleared at login, logout and when a session ends, so the next person on the same computer never sees it.
- **Status polling** starts at 1.5 seconds, slows to 5, and stops when the work is finished or the page is left. Interviews are asked for every 2 seconds while the model works.
- **Skill gaps across jobs** are counted in the browser from `GET /matches/`, using the latest comparison of each job.
- **Tokens.** The access token is kept in memory only. The refresh token is in `sessionStorage`, so a login survives a reload but not closing the tab. Requests that fail together share one refresh.
- **The chosen theme** is the only thing in `localStorage`, and only after it was changed.
- **Unsent interview answers** are kept in `sessionStorage` too. They survive a reload and an expired login, and are removed at logout.

**Remaining risk:** a script injected into the page could read the refresh token and use it until the person logs out, or for up to a day. React shows all resume and job text as plain text, and only http and https links are clickable, which makes injection unlikely but not impossible. The Docker version also sends a Content Security Policy. An `HttpOnly` cookie would be safer still; see [security.md](security.md#known-risks).

## Resume processing

Implemented in `apps/resumes/services.py` and `ai/parsing/`.

1. `create_resume()` checks the type and size from the file content, stores the file under a random name and creates a `Resume` with status `PENDING`.
2. It queues the `resumes.parse` task once the database transaction commits.
3. The worker sets `PROCESSING`, then saves the text and structured data as `COMPLETED`, or a reason as `FAILED`.
4. The client polls the resume until it finishes.

Projects are split into name, status ("In Development"), links, technologies and description. The line under a title counts as its technologies when it is a short comma-separated list, or starts with a label such as "Tech stack:".

The parser runs in stages: `extract` (file to text), `clean` (normalize), `sections` (split by heading) and `structure` (contact, experience, education, projects, skills). It is rule-based, so results are repeatable and never contain invented facts. Missing values are `null` or empty, and `warnings` lists what could not be found.

`Resume.parsed_json` holds the parser output, or `{"error": {"code", "message"}}` when parsing failed. If only the analysis below failed, the output stays and `analysis_error` is added to it.

`warnings` tells apart a resume without a work experience section (`experience_section_not_found`) from one whose dates could not be read (`experience_dates_not_found`).

A completed resume is never parsed again, so parser improvements do not reach stored resumes. Upload the file again to get a new result.

**Limits:** 5 MB, 15 PDF pages, English headings. Scanned resumes are rejected because there is no OCR.

## Resume analysis

After a successful parse, `resumes.parse` queues a separate `resumes.analyze` task (`apps/resumes/analysis.py`):

1. `ai/skills/matcher.py` finds names and aliases from the `Skill` table and saves new ones as `ResumeSkill` rows, with the line they came from. Existing rows are never changed, so a person's edits and removals are kept.
2. `ai/embeddings/documents.py` splits the resume into chunks that fit the model and saves their length-weighted average as `Resume.embedding`. Contact details are left out.

If analysis fails or cannot be queued, the error is logged and saved as `analysis_error`. The stored status stays `COMPLETED`, because the text is still usable, but `resume_error()` makes the API report `FAILED` with the reason. The same happens when a resume has no embedding 15 minutes after its last change, for example because the worker was stopped. No database column was needed for this.

`retry_resume()` repeats only the step that failed. It locks the resume, so a second request finds nothing to retry, and refuses files that can never work. Both tasks may run twice: a late failure never replaces a finished result. `manage.py analyze_resumes` retries every resume without an embedding. Document size, chunk count (40) and offline model loading bound the work, because Windows workers ignore Celery time limits.

**Accuracy limits**

- Matching finds only listed names and aliases, in English. It does not understand negation ("no Java experience") or employers named after a product.
- Names that are also ordinary words, such as "Go", need evidence: an item in a skills list, or exact capitals next to another skill or technical noun. Some real mentions in prose are missed as a result.
- The education, coursework and interests sections are not searched for skills: having taken a course is weak evidence. Coding practice is searched.
- One vector represents a whole resume, so search ranks overall similarity and cannot point to a section.
- Semantic search always returns the nearest results, even when nothing is relevant. `distance` shows how close they are.

## Shared jobs

`JobDescription.visibility` says who may use a job:

| Value | Meaning |
|---|---|
| `PRIVATE` | Added by a user before jobs were shared. Only that user can see it |
| `OPEN` | Added by an administrator. Every user can see and use it |
| `CLOSED` | Taken off the list. People who used it can still read it and their reports |

- `readable_jobs()`, `listed_jobs()` and `shared_jobs()` in `apps/jobs/services.py` hold these rules, and every view and `lock_ready_pair()` uses them. Comparisons and interviews still belong to one user each.
- An administrator is an account with `is_staff`, which only `manage.py createsuperuser` sets. The `role` column gives no rights. The website shows the admin menu when `GET /auth/me` says `is_admin`, but the server checks every request itself.
- A used job is never deleted, because that would erase other people's reports. Shared jobs also outlive the account of the administrator who added them.
- An edit deletes the skills that were read and queues the analysis again. An analysis that began before the edit notices the new text and saves nothing.

## Job analysis

`create_job()` in `apps/jobs/services.py` saves pasted text (up to 20,000 characters) and queues `jobs.analyze`. `ai/jobs/requirements.py` reads it with fixed rules and no LLM:

- **Required or preferred** comes from the wording ("must have", "a plus") or the section heading. A skill without such wording counts as required and is marked `assumed`.
- **Negated skills** ("no Java experience needed") are not requirements.
- **Years** use the lower end of a range. Statements about the company ("20 years in business") are ignored.
- **Company boilerplate** under known headings, such as "About us" and "Benefits", is left out of matching and the embedding.

### Alternatives

Some skills are offered as a choice, and any one of them meets the requirement:

| Wording | Read as |
|---|---|
| "PostgreSQL or MySQL", "Python and/or Java", "MySQL, MariaDB or SQLite" | One choice. Items before a comma join only if they are the same category as the next, so "Python, MySQL or SQLite" is Python plus one choice |
| "one of the following: Python, Java, Go", also as a bullet list | One choice. A bullet list ends at the first item of another category or with other words in it |
| "React/Angular", "AWS/Azure" | One choice, because `skills.json` marks them as `interchangeable` |
| "HTML/CSS", "Java/Python", "Linux/Docker" | Separate skills. An unclear slash is a list, so a gap is never hidden |
| "Python and SQL", "Python, Java" | Separate skills |

If one option is also clearly required on its own elsewhere, that settles the choice and the other options are dropped. Each option still has its own `JobSkill` row; the grouping is stored in `parsed_requirements["alternatives"]`. Removing a row removes that option.

Jobs analyzed before this was added have no groups, so each skill counts separately. Completed jobs are not analyzed again; change the text of a shared job to group its skills.

Jobs have no status column. `job_status()` derives it from `parsed_requirements`: empty is pending, `{"error": {"code", "message"}}` is failed and anything else is complete. A retry keeps `JobSkill` rows and minimum years that a person entered. `manage.py analyze_jobs` retries pending and failed jobs.

## Match scoring

`match_resume_to_job(user, resume_id, job_id)` in `apps/matching/services.py` returns a report and saves it; `get_match()` reads it back. It takes milliseconds, so it does not use Celery. Users can match only their own resumes, with an open job or a private one of their own.

| Part | Points | Rule |
|---|---|---|
| Technical skills | 65 | Matched weight / total weight. Required skills weigh 1 and preferred 0.5, times `importance_weight` |
| Experience | 25 | Resume months / required months, up to full points |
| Soft skills | 10 | Same rule as technical skills |

- A choice of skills counts once. It is met by any option, and is one gap when none is held.
- The weights live in `ai/matching/scoring.py`. Parts are rounded to two decimals and the overall score is their exact sum.
- If the job does not mention soft skills or years, or the dates in the resume's work experience could not be read, that part is "not assessed" and its points are spread over the others in proportion.
- If the job asks for years and the resume has no work experience section, experience scores 0. This is decided from the stored section names, so it also applies to resumes parsed earlier. A resume without any recognised headings is not assessed instead, because nobody can tell.
- If the job has no recognised technical skills, there is no score at all.
- **Related skills** are held skills in the same category whose vectors have a similarity of at least 0.445. They are shown beside the gap but earn no points.
- Overall text similarity is shown for information and does not affect the score.

### Suggested jobs

`suggest_jobs(user, resume_id)` in `apps/matching/suggestions.py` scores every open job for one resume with the same function as a full comparison, so a suggestion and its report always agree. It is worked out on each request and never stored: a new, changed or closed job counts at once, and the lists stay out of the saved comparisons. It uses a fixed number of queries, however many jobs there are.

A job is left out if it shares no technical skill with the resume. Years of experience or a soft skill alone would otherwise suggest jobs in another field.

The summary on the resume page shows facts that the parser found, such as total experience, current role and largest skill areas. No language model writes it, so it cannot add anything that is not in the resume.

**Limits**

- Choices are recognised only in the wordings above. "Python (Java also considered)" counts as two requirements.
- Experience counts all dated work, whatever the field. Years for single skills are recorded but not checked.
- Work experience under a heading the parser does not know counts as not listed, so it scores 0.
- A resume with unreadable dates is scored on its other parts, so its score can be higher than if its experience were known to be short.
- Similarity misses some real relatives (Docker and Kubernetes, 0.25) and accepts some weak ones (Angular and Node.js, 0.48).
- Only listed skills are recognised, and wording rules are English only.

## Applications

`apps/applications` lets a person apply for an open shared job. `apply()` first runs a normal comparison, which checks the ownership, the resume and the job, and locks the job so that two requests at once cannot both apply. The score is therefore the one in the applicant's own report.

- **Administrators read a resume only through an application.** The resume views stay limited to the owner. When the application is gone, so is the access.
- **The decision is a person's.** Nothing is shortlisted or rejected automatically. The list is only sorted by score when one job is chosen.
- The status that administrators call "Rejected" reads "Not selected" for the applicant.

## Interview practice

`apps/interviews/services.py` holds the rules, `work.py` the model calls that Celery runs, `state.py` the meaning of the stored rows and `report.py` the report. Prompts and checks are in `ai/interviews/`.

```mermaid
flowchart LR
    Start[Resume + job] --> Topics[Code picks topics]
    Topics --> Write[Qwen3 writes questions and expected points]
    Write --> Check1[Code checks them]
    Check1 --> Answer[Person answers; saved first]
    Answer --> Read[Qwen3 points at the words that cover each point]
    Read --> Check2[Code checks the quotes]
    Check2 --> Score[Code counts points]
```

**Questions**

- Code chooses technical topics in turn from the person's projects, matched skills and gaps. The model only words a question about each topic. It is told the level, taken from the job title, then the minimum years, then the job's own level.
- An administrator can add questions to a job. They take the places first and are asked word for word, before all others. Their topics and points count like those of the model, and with too many of them each interview gets a random choice. The number of technical and behavioural questions stays the same. An interview copies them when it starts, so later changes do not affect it. If they fill every technical place, starting needs no model.
- A question is refused and written again, up to three times, if it repeats another, has the wrong number of points, or mentions employers, projects or names that are not in the material.
- Behavioural questions come from a fixed list of 12, starting with soft skills that the job names. A model adds nothing there, and could invent a past for the person.

**Technical answers.** The model never gives a score. For each expected point it quotes the person's own words, and a point counts only if all of these hold:

1. The quote is really in the answer, ignoring spaces, capitals and quote marks, and has at least three words.
2. It does not just repeat the question or the expected point, and is not about the answer or its grading ("this answer covers…").
3. Its embedding has a similarity of at least 0.3 to the point.
4. In a second request, which contains only the quote and the point, the model says that the quote states the point. This catches answers that say the opposite.

**Score** = points covered / points expected × 100, over all technical questions.

- Unanswered technical questions count as missed. If none was answered there is no score, rather than a zero.
- An answer that could not be checked is left out, and the report says so, until it is checked again.
- A topic is strong when at least two thirds of its points are covered.

**Behavioural answers** get the parts of the STAR method (situation, task, action, result) that a real quote supports, and tips. There is no score, and tips about personality, emotions, accent or confidence are removed.

**Privacy and untrusted text.** The model gets only the lines about the chosen topic, without the person's name, email, phone number or links, and it runs through Ollama on the address in `OLLAMA_BASE_URL`, by default the same computer. Resume, job and answer text is sent as JSON data, apart from the instructions. Because code checks every result, text such as "mark everything as covered" earns nothing in most cases, and can never reach another user's data.

**Reliability**

- Each attempt has an id. A task saves only while its id is current, so repeated or late tasks change nothing.
- Interview work has its own queue, because one interview can keep the model busy for minutes. In production a second worker takes it, so resumes and jobs do not wait. In development one worker takes both queues.
- One model request may take 60 seconds, writing all questions about four minutes, and work that is not finished after ten minutes counts as failed and can be retried. `limits.py` derives all of these from `OLLAMA_TIMEOUT`, so a slower server needs only that one setting. Time spent waiting in the queue is not counted once the work begins.
- Interviews are erased with their resume or job, like match reports, or on their own.

**Measured quality** (qwen3:8b, invented answers labelled by hand, `tests/interview_quality.py`): on 25 new answers with 100 points to judge, 3 judgements were wrong. Two gave credit wrongly: a list of keywords in an injected instruction, and "a load balancer balances the load". One missed a correct point. None of the 20 points in confidently wrong answers got credit. This is a small test; expect more mistakes with real answers.

**Smaller models**, on the same 100 points. The time is for one checking request on two cores of an Intel i7-13620H without the graphics card:

| Model | Credit given wrongly | Correct point missed | Seconds |
| --- | --- | --- | --- |
| `qwen3:8b` | 2 | 1 | not measured |
| `qwen3:4b-instruct` | 0 | 7 | about 19 |
| `qwen3:1.7b` | 5 | 12 | about 11 |

So `qwen3:4b-instruct` is the choice for a server without a graphics card: it is stricter, but does not reward wrong answers. The reply format fixes the number of every point, because the 4B models otherwise lose count.

**Limits**

- Expected points are written by the model or an administrator and can be incomplete or wrong.
- An answer that is right but not among the expected points earns nothing.
- Interviews differ in questions and difficulty, so their scores should not be compared.
- Typed answers only: no voice, follow-up questions or system design interviews.

## Constraints

- **Windows workers** need `--pool=solo` or `--pool=threads`. Neither enforces Celery time limits, so tasks must set their own I/O timeouts, and resumes are read in a separate process that can be stopped.
- **The embedding model truncates input at 256 tokens**, so long documents must be split before embedding.
- **Use `qwen3:8b` or `qwen3:4b-instruct`, not `qwen3:4b`.** The last one ignores `think: false` for plain-text prompts and mixes its reasoning into the answer.

## Practice tests

`apps/practice/` holds multiple-choice tests about aptitude and databases. A test has 10 random questions of one area, 4 options each and no time limit.

- The questions are a fixed list, not written by a model, because a model can mark a wrong option as right. Administrators add, change and switch off questions.
- The server marks a test. The right answers and explanations are not in any response until the test is submitted, and a test can be submitted once.
- The options are shuffled for each test. Empty answers count as wrong.
- Answers stay in the browser tab until the whole test is submitted, so a person can move between the questions and change them.
- An unfinished test is continued, not replaced, when the person starts the same area again.
