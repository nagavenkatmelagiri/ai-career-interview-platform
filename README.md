# AI Career & Interview Intelligence Platform

A platform that analyzes resumes, compares them with job descriptions, identifies skill gaps and runs AI-assisted mock interviews. AI models run locally.

**Status:** environment, resume parsing (PDF and DOCX), skill matching, semantic search, job analysis and match scoring are complete. Domain APIs, interview practice and the frontend are not implemented yet.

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
  core/          Shared base models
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

## Try the resume parser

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
