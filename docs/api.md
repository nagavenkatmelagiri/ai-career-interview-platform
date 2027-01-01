# REST API

JSON API built with Django REST Framework. The full schema is at `/api/schema/` and can be tried in a browser at `/api/docs/`. That page loads Swagger UI from the internet.

## Conventions

- **Base URL:** `/api/v1`
- **Login:** every endpoint needs `Authorization: Bearer <access token>`, except register, token, refresh, logout, the two for a forgotten password and the one that confirms an address. The schema and docs pages are also public, but off in production.
- **Content type:** `application/json`; resume uploads use `multipart/form-data`.
- **Background work:** uploads and jobs return at once. Poll the `status/` endpoint every second or two until `ready_to_match` is `true` or `status` is `FAILED`. Every failure ends in `FAILED`: at any step, `error` says why, and work that is still unfinished 15 minutes after its last step is reported as `stalled`. A resume can be [tried again](#resumes). Interviews are polled at their own address.
- **Lists** are newest first: `{"count", "next", "previous", "results"}`, 20 per page. Use `?page=` and `?page_size=` (up to 100).
- **Someone else's object** returns 404, the same as one that does not exist.

### Errors

```json
{"detail": "Only PDF and DOCX resumes are supported.", "code": "unsupported_type"}
```

Use `code` in programs; `detail` is for people and its wording may change. Problems with a form's fields are listed by field instead: `{"email": ["Enter a valid email address."]}`.

| Status | Meaning |
|---|---|
| 400 | Invalid input, or a file or job text that cannot be used |
| 401 | Missing, expired or invalid token, a session ended by a password change, or a wrong email or password |
| 404 | Not found, deleted, or belongs to someone else |
| 403 | Registration is closed on this server |
| 409 | Not possible in the current state, such as matching a resume that is still processing |
| 413 | The request is too large: 6 MB for uploads, 1 MB for everything else |
| 415 | Wrong content type |
| 429 | Too many requests; see the `Retry-After` header |

### Rate limits

Set in `DEFAULT_THROTTLE_RATES` in `config/settings.py`. Every request counts towards the general limit, and the others count only POST. Normal polling stays far below the general limit. Without Redis the general limit is off, so saved results can still be read.

| Requests | Limit |
|---|---|
| All requests, except the health check | 240 per minute per user, or per IP address without a login |
| Register | 10 per hour per IP address |
| Log in | 10 per minute per IP address |
| Refresh the access token | 60 per minute per IP address |
| Wrong passwords | 20 per hour per account, from any address |
| Password changes | 10 per hour per user |
| Asking for a link to choose a new password | 10 per hour per IP address, and one email in 5 minutes per account |
| Using a link from an email | 30 per hour per IP address |
| Sending the confirmation again | 5 per hour per user |
| Account deletion | 5 per hour per user |
| Resume uploads and retries, together | 20 per hour per user |
| New jobs, by administrators | 30 per hour per user |
| Comparing a resume with a job | 60 per hour per user |
| Starting an interview, or retrying its questions | 10 per hour per user |
| Interview answers and repeated checks | 60 per hour per user |
| Starting a practice test | 60 per hour per user |
| Applying for a job | 30 per hour per user |

Counters are kept in Redis. Behind a reverse proxy, set `NUM_PROXIES`; otherwise all visitors share the proxy's address and one limit.

## Endpoints

| Method and path | Purpose |
|---|---|
| `POST /auth/register` | Create an account |
| `POST /auth/token` | Log in |
| `POST /auth/token/refresh` | Get a new access token |
| `POST /auth/logout` | Cancel a refresh token |
| `GET /auth/me` | Your profile |
| `PATCH /auth/me` | Change your profile |
| `POST /auth/password` | Change your password |
| `POST /auth/password/forgot` | Ask for a link to choose a new password |
| `POST /auth/password/reset` | Choose a new password with that link |
| `POST /auth/email/confirm` | Confirm your address with the link from the email |
| `POST /auth/email/resend` | Send that link again |
| `POST /auth/me/delete` | Delete your account and everything in it |
| `GET /resumes/` | List resumes |
| `POST /resumes/` | Upload a resume |
| `GET /resumes/{id}/` | Parsed data and skills |
| `GET /resumes/{id}/status/` | Processing progress |
| `POST /resumes/{id}/retry/` | Repeat the step that failed |
| `DELETE /resumes/{id}/` | Delete a resume |
| `GET /resumes/{id}/suggested-jobs/` | The open jobs that fit the resume, best first |
| `GET /jobs/` | List the open jobs |
| `GET /jobs/{id}/` | Text and requirements |
| `GET /jobs/{id}/status/` | Analysis progress |
| `DELETE /jobs/{id}/` | Delete a job that you added yourself in an earlier version |
| `POST /jobs/{id}/match/{resume_id}/` | Compare, or refresh an earlier comparison |
| `GET /jobs/{id}/match/{resume_id}/` | Read the last comparison |
| `GET /matches/` | List your comparisons |
| `GET /applications/` | List your applications |
| `POST /applications/` | Apply for an open job |
| `DELETE /applications/{id}/` | Withdraw an application |
| `GET /interviews/` | List interviews |
| `POST /interviews/` | Start an interview |
| `GET /interviews/{id}/` | Progress, feedback and report |
| `DELETE /interviews/{id}/` | Delete an interview |
| `POST /interviews/{id}/retry/` | Try writing the questions again |
| `POST /interviews/{id}/questions/{number}/answer/` | Answer a question |
| `POST /interviews/{id}/questions/{number}/retry/` | Check a saved answer again |
| `POST /interviews/{id}/finish/` | Finish, also before the last question |
| `GET /practice-tests/` | List your practice tests, unfinished ones first |
| `POST /practice-tests/` | Start a practice test, or continue the unfinished one |
| `GET /practice-tests/{id}/` | Questions, and the solutions once submitted |
| `POST /practice-tests/{id}/submit/` | Submit all answers and see the result |
| `GET /admin/jobs/` | List the shared jobs, open and closed |
| `POST /admin/jobs/` | Add a shared job |
| `GET /admin/jobs/{id}/` | Text, requirements and progress of a shared job |
| `PATCH /admin/jobs/{id}/` | Change, open or close a shared job |
| `DELETE /admin/jobs/{id}/` | Delete a shared job that nobody has used |
| `GET /admin/jobs/{id}/interview-questions/` | List your own interview questions for a shared job, oldest first |
| `POST /admin/jobs/{id}/interview-questions/` | Add an interview question |
| `GET /admin/interview-questions/{id}/` | Read an interview question |
| `PATCH /admin/interview-questions/{id}/` | Change an interview question |
| `DELETE /admin/interview-questions/{id}/` | Delete an interview question |
| `GET /admin/applications/` | List applicants; `?job={id}` shows one job, best match first, and `?status=` one status |
| `GET /admin/applications/{id}/` | One applicant with the resume they sent |
| `PATCH /admin/applications/{id}/` | Change the `status` |
| `GET /admin/questions/` | List the practice questions; `?area=DATABASE` shows one area |
| `POST /admin/questions/` | Add a question |
| `GET /admin/questions/{id}/` | Read a question |
| `PATCH /admin/questions/{id}/` | Change a question, or switch it on or off |

The `/admin/` addresses answer 403 unless the account is an administrator.

### Accounts

`POST /auth/register` returns 201:

```json
{"email": "priya@example.com", "password": "<password>", "first_name": "Priya", "last_name": "Sharma"}
```
```json
{"id": "1f912af0-…", "email": "priya@example.com", "first_name": "Priya", "last_name": "Sharma"}
```

Names are optional and other fields are ignored. Emails are stored in lower case, and one address can register once whatever its capitals. The email is also the username, so it is limited to 150 characters. An email with a link to confirm the address follows.

`POST /auth/token` takes `email` and `password`, and returns `access` (30 minutes) and `refresh` (one day). `POST /auth/token/refresh` takes `refresh` and returns a new `access`. `POST /auth/logout` takes `refresh`, cancels it and always answers 204, also for a token that no longer works. Renewing with a cancelled token gets 401 `session_ended`. An access token that was already given out works until it expires.

`GET /auth/me` returns the profile. `PATCH` changes any of the names, `target_title` and `experience_level` (`INTERN`, `JUNIOR`, `MID_LEVEL`, `SENIOR` or `STAFF_LEAD`). Other fields are ignored, and the email cannot be changed.

```json
{
  "id": "1f912af0-…", "email": "priya@example.com", "first_name": "Priya", "last_name": "Sharma",
  "target_title": "Backend Developer", "experience_level": "MID_LEVEL", "date_joined": "2026-12-23T08:09:11.402817Z",
  "is_admin": false, "email_confirmed": true
}
```

`POST /auth/password` takes `current_password` and `new_password`, and returns a new `access` and `refresh`. Every earlier token stops working at once: access tokens get 401 `password_changed` and refresh tokens get 401 `session_ended`.

`POST /auth/password/forgot` takes `email` and answers 204, whether or not that address has an account. The email holds a link to the website's `/reset-password#<token>`, which works once and for one hour. `POST /auth/password/reset` takes that `token` and `new_password`, answers 204, ends every session and also confirms the address.

`POST /auth/email/confirm` takes the `token` of the link `/confirm-email#<token>`, which works for three days, and answers 204. `POST /auth/email/resend` sends that link again, or does nothing if the address is confirmed already. An account can be used without confirming, except for applying for a job. An expired, used or wrong `token` gets 400 `invalid_link`. If the queue is down, asking for an email gets 503 `email_unavailable`.

### Resumes

`POST /resumes/` takes one `file`, a PDF or DOCX of up to 5 MB. The type is checked from the content, not the name. It returns 201:

```json
{
  "id": "7f6fd0fb-…", "status": "PENDING", "error": null, "ready_to_match": false, "can_retry": false,
  "file_name": "resume.pdf", "mime_type": "application/pdf", "file_size_bytes": 54283,
  "created_at": "2026-12-23T08:10:23.028914Z"
}
```

`GET /resumes/{id}/status/` returns the first five fields. `status` is `PENDING`, `PROCESSING`, `COMPLETED` or `FAILED`. `COMPLETED` with `ready_to_match` `false` means that the text was read and skills are still being found. Then either `ready_to_match` turns true, or `status` turns `FAILED`.

After a failure, `error` holds a `code` and `message`, and `can_retry` says whether trying again may help:

| `error.code` | Meaning | `can_retry` |
|---|---|---|
| `queue_unavailable` | The work could not be queued | `true` |
| `internal_error` | Something went wrong while reading the file | `true` |
| `analysis_failed` | The text was read, but finding skills failed | `true` |
| `stalled` | Nothing happened for 15 minutes | `true` |
| `too_little_text` | The text was read, but there is nothing to find skills in | `false` |
| Any other, such as `password_protected` or `no_text` | The file cannot be used | `false` |

`POST /resumes/{id}/retry/` takes no body, repeats only the step that failed and returns the same five fields. It does nothing unless `status` is `FAILED`, so sending it twice is harmless. When `can_retry` is `false` it returns 409 `cannot_retry`.

`GET /resumes/{id}/` adds `parsed_data` (contact, experience, education and more; `null` until the text is read, and kept if only finding skills failed) and `skills`:

```json
{"skill": "Docker", "category": "DEVOPS_TOOL", "source": "Deployed with Docker on AWS", "years_of_experience": null, "proficiency_level": null}
```

Each project in `parsed_data` looks like this. Links are kept as written; `link_labels` holds link text whose address is not shown, such as "Code":

```json
{
  "name": "Kite Shop", "status": "In Development", "links": ["kites.example.com"], "link_labels": ["Code"],
  "technologies": ["React", "Django"], "description": ["Built a shop for kites."]
}
```

`parsed_data` also has `coursework` and `coding_practice` lists. Resumes parsed before these fields existed (`schema_version` 1) do not have them; upload the file again to get them.

The uploaded file itself cannot be downloaded.

### Jobs

Administrators add jobs, and every user can see and use the open ones. `POST /admin/jobs/` takes JSON with pasted text of up to 20,000 characters. **Links are not opened.** `company`, `location` and `is_open` (default true) are optional.

```json
{"title": "Backend Developer", "text": "Requirements\n- Python\n- PostgreSQL or MySQL\n- 3+ years of experience", "company": "Northwind"}
```

It returns 201 with `id`, `status`, `error`, `ready_to_match`, `title`, `company`, `location`, `created_at`, `is_shared` and `is_open`. `GET /jobs/{id}/` adds `text`, `minimum_years` (`null` if not stated) and `requirements`:

```json
{"name": "PostgreSQL or MySQL", "options": ["PostgreSQL", "MySQL"], "is_required": true, "assumed_required": false, "source": "PostgreSQL or MySQL"}
```

Any one of the `options` meets the requirement. `assumed_required` is true when the text does not say whether the skill is required.

- `GET /jobs/` lists a shared job once its analysis is complete. It also lists jobs that the user added before jobs were shared; for those, `is_shared` is false and nobody else can see them, not even an administrator.
- `PATCH /admin/jobs/{id}/` takes only the fields that change. A new title or text is analyzed again, and so is a job whose last analysis failed or stopped. Saved comparisons and interviews stay as they are.
- A closed job (`is_open` false) leaves the list. People who have used it can still read it and their reports, but a new comparison or interview gets `job_closed` (409).
- A job that anybody has compared or practised with cannot be deleted (`job_in_use`, 409). Close it instead.

### Matching

`POST /jobs/{id}/match/{resume_id}/` needs no body and returns the report. `GET` returns the saved report without recalculating it, so POST again after a change. Shortened example:

```json
{
  "analysis_id": "1028a190-…", "resume_id": "7f6fd0fb-…", "job_id": "10e250d2-…",
  "compared_at": "2026-12-23T08:11:02.361665Z",
  "overall_score": 90.0,
  "parts": {
    "technical": {"points": 65.0, "maximum": 65.0, "explanation": "Matched 4 of 4 required and 2 of 2 preferred technical skills: 5 of 5 weighted."},
    "experience": {"points": 25.0, "maximum": 25.0, "explanation": "The resume shows 5 years 7 months; the job asks for 3 years."},
    "soft": {"points": 0.0, "maximum": 10.0, "explanation": "Matched 0 of 1 required soft skills: 0 of 1 weighted."}
  },
  "matched_skills": [{
    "skill": "PostgreSQL or MySQL", "options": ["PostgreSQL", "MySQL"], "met_by": ["PostgreSQL"],
    "category": "DATABASE", "is_required": true, "assumed_required": false,
    "job_source": "PostgreSQL or MySQL", "resume_source": "Built REST APIs in Django and PostgreSQL", "years": null
  }],
  "related_skills": [],
  "missing_skills": [{
    "skill": "Communication", "options": ["Communication"], "category": "SOFT_SKILL", "is_required": true,
    "assumed_required": false, "job_source": "Good communication skills", "years": null
  }],
  "priorities": [{"skill": "Communication", "is_required": true, "related_skills_held": []}],
  "text_similarity": {"value": 0.733, "note": "Overall similarity of the two texts, from 0 to 1. It does not affect the score."},
  "notes": []
}
```

- **A `null` score means "not assessed"**, not zero. `notes` says why.
- `related_skills` are gaps where the person has a similar skill. They earn no points.
- Codes: `resume_processing`, `resume_failed`, `job_processing`, `job_failed` and `job_closed` (409); `not_found` and `match_not_found` (404).

`GET /matches/` lists the saved comparisons, one for each resume and job, newest first. Deleted resumes and jobs are left out. Each row has the ids, `resume_name`, `job_title`, `company`, `compared_at`, `overall_score`, `parts` as above, and `gaps` without source lines:

```json
{"skill": "Tableau or Power BI", "options": ["Tableau", "Power BI"], "category": "DATA_SCIENCE_AI", "is_required": true, "related_skills_held": []}
```

`GET /resumes/{id}/suggested-jobs/` ranks the open jobs that share a technical skill with the resume, highest score first, and sends the best 10. The score is the one a full comparison gives. Nothing is saved. `open_jobs` is how many were compared and `suitable_jobs` how many fit. The codes are the ones for resumes above.

```json
{
  "open_jobs": 11, "suitable_jobs": 1,
  "results": [{
    "job_id": "10e250d2-…", "title": "Backend Developer", "company": "Northwind", "location": null, "overall_score": 72.67,
    "experience": "The resume shows 5 years 7 months; the job asks for 3 years.",
    "matched_skills": ["Django", "Docker", "PostgreSQL"], "missing_required": ["Communication", "Kubernetes"]
  }]
}
```

[Match scoring](architecture.md#match-scoring) explains how points are calculated.

### Applications

`POST /applications/` takes `{"resume_id", "job_id"}`. The job must be an open shared one, and the resume ready. It also saves the comparison, so the applicant can read the report behind the score that administrators see. A person has one application for each job: a second one gets `already_applied` (409). Without a confirmed email address it gets `email_not_confirmed` (409). Other codes are `not_shared` (409) and the ones for matching.

`status` is `APPLIED`, `SHORTLISTED` or `REJECTED`. Only administrators change it, in any direction, so a mistake can be undone. After withdrawing, a person can apply again.

Administrators also get `name`, `email`, `match_score`, `interview_score` and `interview_completed_at`. The last two belong to the latest finished practice interview for that job. A `null` score with a date means that nothing in it was scored. One applicant also has `resume` (`file_name`, `parsed_data`, `skills`), `matched_skills` and `missing_required`.

### Interviews

`POST /interviews/` returns 201. `interview_type` is `TECHNICAL`, `BEHAVIORAL` or `MIXED` (default), and `question_count` is 3 to 8 (default 5). The resume and job must be ready to match.

```json
{"resume_id": "7f6fd0fb-…", "job_id": "10e250d2-…", "interview_type": "MIXED", "question_count": 5}
```

Every interview endpoint answers with the whole interview. Shortened example after one of three answers:

```json
{
  "id": "5b0c3c1e-…", "status": "IN_PROGRESS", "error": null, "interview_type": "MIXED", "difficulty": "MID_LEVEL",
  "job_title": "Backend Developer", "question_count": 3, "answered_count": 1, "technical_score": null,
  "questions": [
    {
      "number": 1, "kind": "technical", "topic": "PostgreSQL", "question": "How does an index make a query faster?",
      "status": "CHECKED", "error": null, "answer": "The database can jump to the rows, but inserts get slower.",
      "points": [
        {"point": "An index avoids scanning the whole table.", "covered": true, "quote": "The database can jump to the rows"},
        {"point": "An index takes extra storage.", "covered": false, "quote": null}
      ],
      "star": null, "tips": null
    },
    {"number": 2, "kind": "technical", "topic": "Docker", "question": "…", "status": "OPEN", "answer": null, "points": null}
  ],
  "report": null
}
```

- **Interview `status`:** `PREPARING` while questions are written, then `IN_PROGRESS`, then `COMPLETED`. `FAILED` means the questions could not be written; use `retry/`.
- **Question `status`:** `OPEN`, `CHECKING`, `CHECKED`, `FAILED` (the answer is saved; use the question's `retry/`) or `NOT_ANSWERED`.
- **Hidden parts:** later questions are not listed before the current one is answered. `points` stays `null` until an answer is checked, and for unanswered questions also after finishing.
- **Answers** take `{"answer": "…"}`, up to 3,000 characters, in order. They cannot be changed.
- **Behavioural questions** have `star` (one entry each for `situation`, `task`, `action` and `result`, with a `quote` or `null`) and `tips`. They never have a score.
- **Repeating a request is safe.** The same answer sent twice is saved and checked once. The same start sent twice while questions are being written returns the same interview.
- **Codes:** `empty_answer` and `too_long` (400); `not_found` (404); `no_technical_topics`, `not_ready`, `not_current`, `already_answered`, `interview_finished` and the matching codes above (409). `error` holds `model_unavailable`, `model_failed`, `queue_unavailable`, `stalled` or `internal_error`.

**Your own questions.** `POST /admin/jobs/{id}/interview-questions/` takes `kind` (`TECHNICAL` or `BEHAVIORAL`), `topic`, `text` of up to 500 characters and, for a technical question, 2 to 5 different `points` that a good answer states. A behavioural question has no points. A job can have 20 (`too_many_questions`, 409). New interviews for the job ask them first. Changing or deleting one does not affect interviews that were already started.

`report` appears once the interview is `COMPLETED`:

```json
{
  "is_final": true, "technical_score": 44.44,
  "calculation": "3/3 + 1/3 + 0/3 = 4 of 9 expected points. 4 ÷ 9 × 100 = 44.44",
  "notes": [], "strong_areas": ["PostgreSQL"], "weak_areas": ["Docker", "Redis"],
  "missed_points": [{"topic": "Docker", "points": ["An image is a read-only template."]}],
  "skill_gaps": [{"skill": "Kubernetes", "is_required": false}]
}
```

A `null` score means "not scored", never zero. `is_final` is false while an answer is unchecked. [Interview practice](architecture.md#interview-practice) explains the score.

### Practice tests

`POST /practice-tests/` with `{"area": "APTITUDE"}` or `{"area": "DATABASE"}` returns 201 with 10 random questions. If the person has an unfinished test in that area, it returns 200 with that one.

```json
{
  "id": "…", "area": "DATABASE", "question_count": 10, "score": null,
  "created_at": "…", "submitted_at": null,
  "questions": [{
    "number": 1, "topic": "Joins", "text": "…", "options": ["…", "…", "…", "…"],
    "chosen": null, "correct": null, "explanation": null
  }]
}
```

`POST /practice-tests/{id}/submit/` takes JSON with one entry for each question: the position of the chosen option, from 0, or `null` for an empty answer, such as `{"answers": [2, 0, null, 1, 3, 0, 0, 2, 1, null]}`. It returns the same shape with `score`, `chosen`, `correct` and `explanation` filled in. The three solution fields stay `null` before that.

Codes: `wrong_answer_count` (400); `not_enough_questions` and `already_submitted` (409).

A question for `POST /admin/questions/` has `area`, `topic`, `text`, four different `options`, `correct` (a position from 0), `explanation` and optionally `is_active`. Questions are switched off, not deleted. Changes do not affect tests that were already started.

### Deleting

`DELETE` returns 204 and erases permanently. There is no undo.

| Deleting | Also erases |
|---|---|
| A resume | Its file, skills, comparisons, interviews and applications |
| A job | Its requirements, comparisons, interviews and interview questions |
| An interview | Its questions, answers and feedback |
| The account | Everything above, and its practice tests. Shared jobs stay, because other people use them |

`POST /auth/me/delete` with `{"password": "..."}` deletes the account and ends all its sessions.
