# Database

PostgreSQL 16 with pgvector, accessed through the Django ORM. The models in `backend/apps/*/models.py` are the source of truth for fields.

| Table | Purpose |
|---|---|
| `accounts_user` | Custom user with role, target title and the time the email address was confirmed |
| `skills_skill` | Canonical skills with aliases, category, optional parent and embedding |
| `resumes_resume` | Uploaded file details, parsing status, extracted data and embedding |
| `resumes_resumeskill` | Skills found in a resume |
| `jobs_jobdescription` | Job text, parsed requirements and embedding |
| `jobs_jobskill` | Required and preferred skills for a job |
| `matching_matchanalysis` | Scores and skill gaps for a resume and job |
| `interviews_interviewsession` | Mock interview and overall scores |
| `interviews_interviewturn` | One question, answer and its evaluation |
| `interviews_jobquestion` | An interview question that an administrator wrote for a shared job |
| `applications_application` | One person's application for a shared job, with the resume and the status |
| `practice_practicequestion` | Multiple-choice questions of the practice tests |
| `practice_practicetest` | One person's test: a copy of its questions, the answers and the score |

Every domain table has a UUID primary key plus `created_at`, `updated_at`, `is_deleted` and `deleted_at`. Deleting erases rows. `is_deleted` marks rows that earlier versions only hid; queries still leave them out, and `manage.py erase_leftovers` lists them.

## Skill list

`backend/apps/skills/data/skills.json` is the source of truth for the skills it lists. `manage.py load_skills` validates the file and then, in one transaction, creates missing skills and updates changed ones, matching on `name`.

- No name or alias may belong to two skills, ignoring case. This includes skills already in the database.
- Skills that are not in the file are never changed or deleted, except that a missing embedding is filled in.
- Renaming a skill in the file creates a new skill and leaves the old one.
- `ambiguous` marks names that are also ordinary words, such as "Go". `interchangeable` names a family of rivals, such as React and Angular, so that a slash between them means "or". Both guide text matching and are not stored in the database.

A skill's embedding is built from its name and aliases. `load_skills` rebuilds it when the aliases change; run `embed_skills` after editing skills any other way.

## Vector search

Skills, resumes and job descriptions each have a 384-dimension embedding with an HNSW index built for cosine distance. Use `CosineDistance`; other distance functions cannot use the index.

```python
from pgvector.django import CosineDistance

matches = (
    Resume.objects.filter(embedding__isnull=False)
    .order_by(CosineDistance("embedding", job.embedding))[:5]
)
```

HNSW applies filters such as the owner after it picks candidates, so a filtered query can return too few rows. `core.vector_search.nearest` handles this with iterative scans (pgvector 0.8 or later) and an exact scan as a fallback. Use it through `search_resumes(user, query)`, which only returns that user's resumes, and `search_skills(query)`.

## Match results

Each resume and job pair has one `matching_matchanalysis` row, updated on every run. `hard_skill_score`, `experience_score` and `soft_skill_score` hold points and add up to `overall_score`. **`-1` means "not assessed"**, so leave those rows out of averages; the API shows it as `null`. `learning_roadmap` holds the gaps in priority order (`priorities`) and the rest of the report (`score_details`), which has no columns of its own.

## Interviews

An `interviews_interviewsession` row is `SCHEDULED` while its questions are written, then `IN_PROGRESS`, then `COMPLETED`. `detailed_report` holds the plan (topics and facts), the skill gaps at the start, and the state of the current attempt. `technical_score` is empty when nothing was scored, and `overall_score` always equals it.

Each question is an `interviews_interviewturn` row:

| Column | Content |
|---|---|
| `target_competency` | The topic |
| `expected_rubric` | Kind of question and, for technical ones, the expected points |
| `candidate_transcript` | The typed answer |
| `feedback_json` | Covered points or tips, and the state of the current check |
| `star_breakdown` | Quote for each part of a behavioural story |
| `score` | Technical questions only |

The columns for communication, technical depth, audio, duration and `feedback_summary` are not used.

An `interviews_jobquestion` row belongs to a shared job and is erased with it. `points` holds what a good technical answer states, and is empty for a behavioural question. Interviews copy the question into their plan, so no interview refers to this table.

## Migrations

Django migrations own all application tables. The first `skills` migration also enables pgvector, so new and test databases work without manual setup. `database/schema.sql` only enables extensions when Docker creates a new volume.

## Applications

An `applications_application` row links a person, a resume and a shared job, once for each person and job (`uq_application_user_job`). It holds only the status. The match score and the interview result are read from their own tables, so they are never copied. The row goes with the resume or the account. A job with applications is not deleted.

## Practice tests

`backend/apps/practice/data/questions.json` holds the 80 starter questions. `manage.py load_questions` adds the ones that are missing, matching on `code`. It never changes a question that is already in the database, so an administrator's edits are kept. Questions that administrators add have no `code`.

A `practice_practicetest` row keeps its own copy of the questions, with the options in the order that this person saw. Later edits therefore do not change a test. `submitted_at` and `score` are empty until the test is submitted, and a person has at most one unfinished test in each area (`uq_open_practice_test`).
