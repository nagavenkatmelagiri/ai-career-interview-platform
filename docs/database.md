# Database Schema & Models

The primary datastore is PostgreSQL 16. We use the `pgvector` extension to handle similarity searches directly in the database.

Database interaction is managed via the **Django ORM** using the `pgvector.django` package. This eliminates the need for raw SQL queries when performing nearest-neighbor searches.

## Core Django Models (Conceptual)

### `users_user`
Managed by Django's custom `AbstractUser`.
- `id` (UUID, Primary Key)
- `email` (String, Unique)
- `password` (Hashed String)
- `created_at` (DateTime)

### `resumes_resume`
- `id` (UUID, Primary Key)
- `user_id` (ForeignKey -> users_user)
- `file_url` (String, S3 Path)
- `parsed_data` (JSONB)
- `embedding` (VectorField(dimensions=384)) *// Handled via pgvector.django*
- `created_at` (DateTime)

### `jobs_jobdescription`
- `id` (UUID, Primary Key)
- `user_id` (ForeignKey -> users_user)
- `title` (String)
- `raw_text` (Text)
- `embedding` (VectorField(dimensions=384))
- `created_at` (DateTime)

### `interviews_interviewsession`
- `id` (UUID, Primary Key)
- `user_id` (ForeignKey -> users_user)
- `resume_id` (ForeignKey -> resumes_resume)
- `job_id` (ForeignKey -> jobs_jobdescription)
- `status` (Enum: IN_PROGRESS, COMPLETED)
- `score` (Integer, Nullable)
- `created_at` (DateTime)

### `interviews_interviewturn`
- `id` (UUID, Primary Key)
- `session_id` (ForeignKey -> interviews_interviewsession)
- `turn_number` (Integer)
- `ai_question` (Text)
- `user_answer_transcript` (Text)
- `user_audio_url` (String, Nullable)
- `ai_feedback` (Text)
- `created_at` (DateTime)

## Vector Search Implementation

Using `pgvector.django`, a similarity search for matching a job description embedding against resumes will look like this in the Django application code:

```python
from pgvector.django import L2Distance
from .models import Resume

# Find the top 5 resumes closest to a given job_embedding
matches = Resume.objects.order_by(L2Distance('embedding', job_embedding))[:5]
```

## Migrations

All schema changes, including application tables and ENUMs (now implemented using Django TextChoices), are managed entirely by Django's built-in migration system (`python manage.py makemigrations` and `python manage.py migrate`).

We include an initial raw SQL script (`database/schema.sql`) in the Docker configuration purely to initialize database-level extensions (like `vector`, `uuid-ossp`). It no longer contains application table creations.
