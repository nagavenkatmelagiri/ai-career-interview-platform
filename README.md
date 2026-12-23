# AI Career & Interview Intelligence Platform

A platform that analyzes resumes, compares them with job descriptions, identifies skill gaps and runs AI-assisted mock interviews. AI models run locally.

**Status:** environment, resume parsing (PDF and DOCX), skill matching, semantic search, job analysis, match scoring and the REST API are complete. Interview practice and the frontend are not implemented yet.

## Stack

- **Backend:** Django 5.2 LTS, Django REST Framework, Celery
- **Data:** PostgreSQL 16 with pgvector, Redis
- **AI:** sentence-transformers (all-MiniLM-L6-v2), spaCy, Ollama with Qwen3
- **Frontend (planned):** React

## Structure

```text
backend/
  config/        Settings, URLs, Celery app
  apps/          Django apps; these own all database access
  ai/            Framework-independent AI code; never imports Django
  core/          Shared base models and API behaviour
  tests/
database/        Extension setup for a new PostgreSQL volume
docs/            Architecture, database and API documentation
```

`ai-services/` and `docker/` are leftovers from an earlier microservice design and are not used.

## Development setup (Windows PowerShell)

Requires Python 3.13, Docker Desktop and [Ollama](https://ollama.com). PostgreSQL uses host port **5433** so it can run beside a native installation on 5432.

```powershell
docker compose up -d
ollama pull qwen3:8b

cd backend
python -m venv venv
venv\Scripts\python -m pip install -r requirements/dev.txt
Copy-Item .env.example .env   # then fill in SECRET_KEY and the database password
venv\Scripts\python manage.py migrate
venv\Scripts\python manage.py load_skills   # adds the skill list and its embeddings
venv\Scripts\python manage.py runserver
```

Run a Celery worker in a second terminal, from `backend/`. Windows does not support Celery's default prefork pool:

```powershell
venv\Scripts\python -m celery -A config worker --pool=solo -l info
```

API docs are at `http://127.0.0.1:8000/api/docs/`.

## Try it with your own resume

Needs an internet connection, because the docs page loads its interface from a CDN.

1. Start the containers, server and worker as shown above. Leave both terminals open.
2. Open `http://127.0.0.1:8000/api/docs/`. For each request below, open it, click **Try it out**, fill it in and click **Execute**.
3. `POST /api/v1/auth/register`: enter an email and a password. Delete the name lines or fill them in.
4. `POST /api/v1/auth/token`: use the same email and password, then copy the `access` value from the response, without its quotes.
5. Click **Authorize** at the top, paste the value, then click **Authorize** and **Close**. It lasts 30 minutes; after that, repeat steps 4 and 5.
6. `POST /api/v1/resumes/`: choose your PDF or DOCX and execute. Copy the `id` from the response.
7. `POST /api/v1/jobs/`: enter a `title` and the job's `text`. JSON text must be on one line, so replace line breaks with `\n` and write `\"` for quotes. Copy the `id`.
8. `GET /api/v1/resumes/{resume_id}/status/` and `GET /api/v1/jobs/{job_id}/status/`: repeat until `ready_to_match` is `true`. The first run is slower while the model loads. If it stays `PENDING`, check that the worker is running.
9. `POST /api/v1/jobs/{job_id}/match/{resume_id}/`: read the score, matched skills and gaps.

Press Ctrl+C in each terminal to stop. Your resume is stored in `backend/media/`, which git ignores, and deleting it through the API does not remove the file.

## Try only the resume parser

From `backend/`. This prints the result and stores nothing:

```powershell
venv\Scripts\python -m ai.parsing C:\path\to\resume.pdf
```

## Maintenance commands

All are safe to repeat and accept `--dry-run`:

| Command | Purpose |
|---|---|
| `load_skills` | Add or update skills from `apps/skills/data/skills.json`, then build missing embeddings |
| `embed_skills` | Rebuild embeddings of skills whose name or aliases changed outside the list |
| `analyze_resumes` | Find skills and build embeddings for parsed resumes that have none (`--all` for every one) |
| `analyze_jobs` | Analyze job descriptions that are pending or failed |

## Tests

From `backend/`, with Docker and Ollama running:

```powershell
venv\Scripts\python -m pytest
venv\Scripts\python -m pytest -m "not integration"   # needs PostgreSQL only
```

The first run downloads the embedding model.

## Documentation

- [Architecture](docs/architecture.md)
- [Database](docs/database.md)
- [API](docs/api.md)
