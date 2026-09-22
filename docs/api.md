# REST API Specifications

The platform uses a RESTful JSON API. The core gateway is implemented in Django using Django REST Framework (DRF).

## Global Conventions
- **Base URL**: `/api/v1`
- **Authentication**: Bearer Token (JWT generated via SimpleJWT). Header: `Authorization: Bearer <token>`
- **Content-Type**: `application/json` (except for file uploads which use `multipart/form-data`)
- **OpenAPI Schema**: Available at `/api/v1/schema/` (Swagger UI at `/api/v1/schema/swagger-ui/` via `drf-spectacular`).

## Core Backend API (Django)

### Authentication
- `POST /api/v1/auth/register` - Create a new user account.
- `POST /api/v1/auth/token` - Obtain JWT access and refresh tokens.
- `POST /api/v1/auth/token/refresh` - Refresh the access token.

### Resumes
- `POST /api/v1/resumes/` (Multipart) - Upload a new resume PDF.
- `GET /api/v1/resumes/` - List user's uploaded resumes.
- `GET /api/v1/resumes/{id}/` - Get detailed parsed data for a specific resume.

### Job Descriptions & Matching
- `POST /api/v1/jobs/` - Submit a job description URL or text.
- `GET /api/v1/jobs/{id}/match/{resume_id}/` - Get skill gap analysis and fit score.

### Mock Interviews
- `POST /api/v1/interviews/` - Initialize a new mock interview session based on a job & resume.
- `GET /api/v1/interviews/{id}/` - Get interview session state and history.
- `POST /api/v1/interviews/{id}/turn/` (Multipart/Audio) - Submit audio answer, receive transcription and next question.

---

## Internal AI Microservices (FastAPI)

*Note: These APIs are NOT exposed to the public internet. They are accessed exclusively by the Django backend via `INTERNAL_API_KEY`.*

### Resume Service (Port 8001)
- `POST /api/v1/ai/parse`
  - Payload: `{ "file_url": "s3://..." }`
  - Response: `{ "skills": [], "experience": [], "education": [] }`

### NLP Service (Port 8002)
- `POST /api/v1/ai/embed`
  - Payload: `{ "text": "Python developer..." }`
  - Response: `{ "embedding": [0.12, -0.05, ...] }`
- `POST /api/v1/ai/match`
  - Payload: `{ "resume_text": "...", "job_text": "..." }`
  - Response: `{ "score": 85, "missing_skills": ["Docker", "AWS"] }`

### Interview Service (Port 8003)
- `POST /api/v1/ai/interview/turn`
  - Payload: `Multipart (audio file, session_history JSON)`
  - Response: `{ "transcription": "...", "feedback": "...", "next_question": "..." }`
