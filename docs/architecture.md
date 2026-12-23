# Architecture

The platform is a **Django modular monolith**. Celery runs slow AI work in the background, using the same codebase.

```mermaid
flowchart LR
    UI[React frontend - planned] -->|REST + JWT| API[Django / DRF]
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
- `backend/ai/` holds parsing, embedding and LLM code. It never imports Django. Callers pass in plain data and configuration, and get plain data back.
- `backend/core/` holds shared base models.

## Decisions

| Decision | Reason |
|---|---|
| No FastAPI microservices | One deployable unit is simpler to build, test and run |
| Local `MEDIA_ROOT`, no MinIO | Enough for the MVP. Uploads are private and must not be served directly |
| Status polling, no WebSockets | Parsing and matching jobs are short; clients poll the record's status |
| Embeddings on CPU | MiniLM is small, so GPU memory stays free for Ollama |
| Local LLM through Ollama | No API cost, and resumes stay on the machine |

## Resume processing

Implemented in `apps/resumes/services.py` and `ai/parsing/`. The upload and status endpoints are not built yet.

1. `create_resume()` checks the type and size from the file content, stores the file under a random name and creates a `Resume` with status `PENDING`.
2. It queues the `resumes.parse` task once the database transaction commits.
3. The worker sets `PROCESSING`, then saves the text and structured data as `COMPLETED`, or a reason as `FAILED`.
4. The client polls the resume until it finishes.

The parser runs in stages: `extract` (file to text), `clean` (normalize), `sections` (split by heading) and `structure` (contact, experience, education, projects, skills). It is rule-based, so results are repeatable and never contain invented facts. Missing values are `null` or empty, and `warnings` lists what could not be found.

`Resume.parsed_json` holds the parser output, or `{"error": {"code", "message"}}` when parsing failed.

**Limits:** 5 MB, 15 PDF pages, English headings. Scanned resumes are rejected because there is no OCR.

## Constraints

- **Windows workers** need `--pool=solo` or `--pool=threads`. Neither enforces Celery time limits, so tasks must set their own I/O timeouts.
- **The embedding model truncates input at 256 tokens**, so long documents must be split before embedding.
- **Use `qwen3:8b`, not `qwen3:4b`.** The installed 4b build ignores `think: false` for plain-text prompts and mixes its reasoning into the answer.
