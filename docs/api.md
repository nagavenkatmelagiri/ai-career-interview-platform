# REST API Specifications

The platform uses a RESTful JSON API built with Django REST Framework (DRF).

**Only the schema and Swagger UI exist today.** The endpoints below are the planned design.

## Global Conventions
- **Base URL**: `/api/v1`
- **Authentication**: Bearer Token (JWT generated via SimpleJWT). Header: `Authorization: Bearer <token>`
- **Content-Type**: `application/json` (except for file uploads which use `multipart/form-data`)
- **OpenAPI Schema**: Available at `/api/schema/` (Swagger UI at `/api/docs/`, via `drf-spectacular`).

## Planned endpoints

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
