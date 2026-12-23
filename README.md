# AI Career & Interview Intelligence Platform

A platform that analyzes resumes, compares them with job descriptions, identifies skill gaps and runs practice interviews. AI models run locally.

**Status:** environment, resume parsing (PDF and DOCX), skill matching, semantic search, job analysis, match scoring, interview practice, the REST API and the website are complete. It is not deployed yet.

## Stack

- **Backend:** Django 5.2 LTS, Django REST Framework, Celery
- **Data:** PostgreSQL 16 with pgvector, Redis
- **AI:** sentence-transformers (all-MiniLM-L6-v2), spaCy, Ollama with Qwen3
- **Frontend:** React, TypeScript, Vite, Tailwind CSS, TanStack Query, Recharts

## Structure

```text
backend/
  config/        Settings, URLs, Celery app
  apps/          Django apps; these own all database access
  ai/            Framework-independent AI code; never imports Django
  core/          Shared base models and API behaviour
  tests/
frontend/        React website; see frontend/README.md
database/        Extension setup for a new PostgreSQL volume
docs/            Architecture, database and API documentation
```

`ai-services/` and `docker/` are leftovers from an earlier microservice design and are not used.

## Development setup (Windows PowerShell)

Requires Python 3.13, Node.js 22.22 or newer, Docker Desktop and [Ollama](https://ollama.com). PostgreSQL uses host port **5433** so it can run beside a native installation on 5432.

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

Start the website in a third terminal, from `frontend/`:

```powershell
npm ci        # first time only
npm run dev
```

Open `http://localhost:5173`. API docs are at `http://127.0.0.1:8000/api/docs/`.

## Try it with your own resume

1. Start the containers, server, worker and website as shown above. Leave the three terminals open.
2. Open `http://localhost:5173` and create an account.
3. **Resumes:** upload your PDF or DOCX. The first run is slower while the model loads. If it stays "Waiting", check that the worker is running.
4. **Jobs:** paste a job description.
5. On the job's page, click **Compare** to read the score, matched skills and gaps.
6. **Interviews:** start an interview for that resume and job. This needs Ollama to be running.

After updating the code, restart the worker: unlike the server and website, it does not reload by itself.

Press Ctrl+C in each terminal to stop. Your resume is stored in `backend/media/`, which git ignores, and deleting it on the website does not remove the file.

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

The first run downloads the embedding model. To measure how well the local model checks invented interview answers:

```powershell
venv\Scripts\python -m tests.interview_quality held_out
```

 Frontend tests are described in [frontend/README.md](frontend/README.md#tests).

## Documentation

- [Architecture](docs/architecture.md)
- [Database](docs/database.md)
- [API](docs/api.md)
- [Frontend](frontend/README.md)
