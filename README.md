# CareerAI: AI career and interview platform

Upload a resume, choose a job, and see how well they fit, which skills are missing, and how you do in a practice interview. In this setup the AI models run on the same computer as the application, through [Ollama](https://ollama.com), so no outside AI service is used.

![Match report](docs/screenshots/match-report.png)

## What it does

- **Reads resumes** (PDF and DOCX): contact details, experience, education, projects and skills.
- **Reads job descriptions:** required and preferred skills, choices such as "PostgreSQL or MySQL", and years of experience.
- **Explains the match:** a score out of 100 built from fixed rules, with the sentence behind each matched skill.
- **Suggests jobs:** after an upload, a short summary of the resume and the open jobs that fit it best, with the reasons.
- **Takes applications:** a person applies for an open job inside CareerAI and follows the status. The page says beforehand what the administrators will see.
- **Shows skill gaps** for one job and across all of them.
- **Runs practice interviews:** questions based on the resume and job, answers checked point by point, and a report.
- **Has practice tests:** ten multiple-choice questions about aptitude or databases, with an explanation for each answer.
- **Has an admin area:** only an administrator manages the jobs that everybody sees, adds interview questions to them, decides about applicants and edits the questions of the practice tests.
- **Deletes for good:** one item, or the whole account with its files.

| Dashboard | Practice interview |
|---|---|
| ![Dashboard](docs/screenshots/dashboard.png) | ![Interview feedback](docs/screenshots/interview-feedback.png) |
| **Skill gaps** | **Dark theme** |
| ![Skill gaps](docs/screenshots/skill-gaps.png) | ![Dashboard in the dark theme](docs/screenshots/dashboard-dark.png) |

The screenshots use invented people and jobs.

## How it works

```mermaid
flowchart LR
    B[Browser] --> W[React website]
    W -->|/api| D[Django REST API]
    D --> P[(PostgreSQL + pgvector)]
    D -->|queue work| R[(Redis)]
    R --> C[Celery worker]
    C --> P
    C --> M[MiniLM embeddings]
    C --> O[Ollama, Qwen3]
```

One Django application, split into apps, owns all data. Slow work runs in a Celery worker while the website asks for progress. The AI code in `backend/ai/` does not depend on Django, so it can be tested alone.

Three decisions worth a look:

- **The match score does not come from a language model.** Fixed rules give the same result every time and can be explained. See [match scoring](docs/architecture.md).
- **The language model is never trusted with a grade.** It must quote the answer for each point, and code checks that the quote is really there before giving credit. See [interview practice](docs/architecture.md#interview-practice).
- **Uploaded files are treated as hostile.** Each is read in a separate process with a time limit and no access to passwords. See [security](docs/security.md).

## How accurate is it?

- Only the 235 skills on its list are recognised, and only in English.
- Scanned resumes are not supported. Unusual layouts can be read wrongly.
- On 25 invented interview answers with 100 points to judge, the model judged 3 wrongly. That is a small test; expect more mistakes with real answers.
- A score is for practice. It does not predict whether someone gets a job.

## Built with

- **Backend:** Python 3.13, Django 5.2, Django REST Framework, Celery
- **Data:** PostgreSQL 16 with pgvector, Redis
- **AI:** sentence-transformers (all-MiniLM-L6-v2), spaCy, Ollama with Qwen3 8B
- **Website:** React 19, TypeScript, Vite, Tailwind CSS, TanStack Query
- **Tests:** 792 backend, 126 website and 6 browser tests, plus automatic checks on every pull request

## Run it

**In Docker:** see [deployment.md](docs/deployment.md). It is not online anywhere.

**For development** (Windows PowerShell), with Python 3.13, Node.js 22.22 or newer, Docker Desktop and [Ollama](https://ollama.com). PostgreSQL uses port **5433**, so it can run beside another one on 5432.

```powershell
Copy-Item .env.example .env                   # then choose a database password
docker compose up -d
ollama pull qwen3:8b

cd backend
python -m venv venv
venv\Scripts\python -m pip install -r requirements/dev.txt
Copy-Item .env.example .env                   # then fill in SECRET_KEY and the same password
venv\Scripts\python manage.py migrate
venv\Scripts\python manage.py load_skills     # adds the skill list and its embeddings
venv\Scripts\python manage.py load_questions  # adds the questions of the practice tests
venv\Scripts\python manage.py runserver
```

In a second terminal, from `backend/`, start the worker. Windows needs `--pool=solo`:

```powershell
venv\Scripts\python -m celery -A config worker --pool=solo -l info
```

This window also shows the emails that the app would send, such as the link for a new password. Open such a link in your browser.

In a third terminal, from `frontend/`, start the website:

```powershell
npm ci        # first time only
npm run dev
```

Jobs are added by an administrator. Create that account from `backend/`, and use the email address in small letters for both the username and the email:

```powershell
venv\Scripts\python manage.py createsuperuser
```

Open `http://localhost:5173`, log in with that email and add a job under "Manage jobs". Then create an ordinary account and upload a resume: the job appears under "Jobs that fit this resume" if they share a technical skill. The API docs are at `http://127.0.0.1:8000/api/docs/`. If a resume stays "Waiting", check that the worker is running. After changing the code, restart the worker; the other two reload by themselves.

To see what the parser reads from a resume without storing anything, run this from `backend/`:

```powershell
venv\Scripts\python -m ai.parsing C:\path\to\resume.pdf
```

## Test it

From `backend/`, with Docker and Ollama running:

```powershell
venv\Scripts\python -m pytest
venv\Scripts\python -m pytest -m "not integration"   # needs PostgreSQL only
venv\Scripts\python -m tests.interview_quality held_out   # how well the model checks answers
```

[frontend/README.md](frontend/README.md#tests) describes the website and browser tests.

## Maintenance commands

Run from `backend/` with `venv\Scripts\python manage.py`. All are safe to repeat.

| Command | Purpose |
|---|---|
| `load_skills` | Add or update skills from `apps/skills/data/skills.json`, then build missing embeddings |
| `embed_skills` | Rebuild embeddings of skills changed outside the list |
| `analyze_resumes` | Find skills for parsed resumes that have none (`--all` for every one) |
| `analyze_jobs` | Analyze job descriptions that are pending or failed |
| `load_questions` | Add missing starter questions from `apps/practice/data/questions.json`; never changes existing ones |
| `erase_leftovers` | List data that older versions only hid, and files without a resume. Erases only with `--erase` |

All except `load_questions` and `erase_leftovers` accept `--dry-run`.

## Folders

```text
backend/config/   Settings, addresses, Celery
backend/apps/     Django apps; these own all database access
backend/ai/       AI code without Django
backend/core/     Shared API behaviour, deletion, logging and alerts
frontend/         Website
docker/           Scripts for the Docker version
database/         Extensions for a new development database
docs/             Documentation
```

## Documentation

[Architecture](docs/architecture.md) · [Security](docs/security.md) · [Deployment](docs/deployment.md) · [API](docs/api.md) · [Database](docs/database.md) · [Website](frontend/README.md)
