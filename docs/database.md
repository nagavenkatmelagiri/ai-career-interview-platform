# Database

PostgreSQL 16 with pgvector, accessed through the Django ORM. The models in `backend/apps/*/models.py` are the source of truth for fields.

| Table | Purpose |
|---|---|
| `accounts_user` | Custom user with role and target title |
| `skills_skill` | Canonical skills with aliases, category, optional parent and embedding |
| `resumes_resume` | Uploaded file details, parsing status, extracted data and embedding |
| `resumes_resumeskill` | Skills found in a resume |
| `jobs_jobdescription` | Job text, parsed requirements and embedding |
| `jobs_jobskill` | Required and preferred skills for a job |
| `matching_matchanalysis` | Scores and skill gaps for a resume and job |
| `interviews_interviewsession` | Mock interview and overall scores |
| `interviews_interviewturn` | One question, answer and its evaluation |

Every domain table has a UUID primary key plus `created_at`, `updated_at`, `is_deleted` and `deleted_at`. Default queries **do not** filter out soft-deleted rows.

## Vector search

Skills, resumes and job descriptions each have a 384-dimension embedding with an HNSW index built for cosine distance. Use `CosineDistance`; other distance functions cannot use the index.

```python
from pgvector.django import CosineDistance

matches = (
    Resume.objects.filter(embedding__isnull=False)
    .order_by(CosineDistance("embedding", job.embedding))[:5]
)
```

## Migrations

Django migrations own all application tables. The first `skills` migration also enables pgvector, so new and test databases work without manual setup. `database/schema.sql` only enables extensions when Docker creates a new volume.
