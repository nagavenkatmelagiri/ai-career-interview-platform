# System Architecture: AI Career & Interview Platform

This document details the software architecture, design patterns, and deployment strategy for the platform.

## 1. Architectural Style
We utilize a **Microservices Architecture** emphasizing domain-driven design, polyglot persistence, and high cohesion.

- **Frontend**: React (Next.js) for SSR and SEO-friendly dynamic routing.
- **Core API Gateway**: Django & Django REST Framework (DRF) acting as the main entry point, handling auth, business logic orchestration, and database interactions.
- **AI Microservices**: FastAPI (Python) for asynchronous, compute-heavy AI tasks (NLP, LLM interactions, Audio processing).
- **Data Persistence**: PostgreSQL 16 with `pgvector` accessed via Django ORM and `pgvector.django`.
- **Blob Storage**: S3-compatible storage (MinIO locally, AWS S3 in prod).
- **Caching**: Redis.

## 2. Component Diagram (C4: Container Level)

```mermaid
C4Context
    title C4 Container Level Diagram

    Person(user, "User", "Job seeker using the platform")

    System_Boundary(platform, "AI Career Platform") {
        Container(webapp, "Web Application", "React / Next.js", "Provides the UI for the user")
        
        Container(django_gateway, "Core Backend (API)", "Django / DRF", "Handles auth, users, orchestration, and primary DB access")
        
        Container(resume_ai, "Resume Service", "FastAPI / Python", "Parses PDFs, extracts text, calls Gemini API")
        Container(nlp_ai, "NLP & Gap Service", "FastAPI / Python", "Generates embeddings, RAG operations")
        Container(interview_ai, "Interview Service", "FastAPI / Python", "Speech-to-Text, Mock Interview FSM")
        
        ContainerDb(postgres, "Relational & Vector DB", "PostgreSQL 16 + pgvector", "Stores user data, resumes, metrics, and vector embeddings")
        ContainerDb(redis, "Cache", "Redis", "Session cache, rate limiting, task queues")
        ContainerDb(minio, "Object Storage", "MinIO / S3", "Stores PDF resumes, audio recordings")
    }

    Rel(user, webapp, "Uses", "HTTPS")
    Rel(webapp, django_gateway, "Makes API calls to", "JSON/REST")
    
    Rel(django_gateway, postgres, "Reads/Writes", "Django ORM / psycopg3")
    Rel(django_gateway, redis, "Reads/Writes", "redis-py")
    Rel(django_gateway, minio, "Reads/Writes", "boto3 / django-storages")
    
    Rel(django_gateway, resume_ai, "Delegates parsing", "HTTP/REST")
    Rel(django_gateway, nlp_ai, "Delegates embeddings", "HTTP/REST")
    Rel(django_gateway, interview_ai, "Delegates interviews", "HTTP/REST")
    
    Rel(resume_ai, minio, "Reads PDFs", "S3 API")
    Rel(interview_ai, minio, "Reads/Writes Audio", "S3 API")
```

## 3. Core Tech Stack Breakdown

### Backend (Django / DRF)
- **Framework**: Django 5.x + Django REST Framework (DRF).
- **Auth**: `djangorestframework-simplejwt` for stateless JWT tokens.
- **API Docs**: `drf-spectacular` for OpenAPI 3 schema generation.
- **DB Client**: `psycopg` (v3) + `pgvector.django` for seamless vector operations in ORM.
- **Server**: Gunicorn with Uvicorn workers (`uvicorn.workers.UvicornWorker`).

### AI Services (FastAPI)
- **Framework**: FastAPI (Async, high performance).
- **LLM Integration**: Google Gemini 1.5 Pro / Flash.
- **Audio Processing**: Whisper API (or local Whisper.cpp if container resources allow).
- **Text Processing**: LangChain / LlamaIndex for RAG orchestration.

### Database
- **Engine**: PostgreSQL 16.
- **Extension**: `pgvector` for storing embedding arrays (fixed at 384 dimensions using sentence-transformers/all-MiniLM-L6-v2).
- **Indexing**: HNSW (Hierarchical Navigable Small World) index configured via Django ORM.

## 4. Sequence Diagrams

### 4.1 Resume Upload & Parsing Flow

```mermaid
sequenceDiagram
    actor User
    participant Frontend as React UI
    participant Django as Django Backend
    participant Storage as MinIO/S3
    participant ResumeAI as Resume Service (FastAPI)
    participant DB as PostgreSQL

    User->>Frontend: Uploads Resume (PDF)
    Frontend->>Django: POST /api/v1/resumes (Multipart)
    Django->>Storage: Save PDF file
    Storage-->>Django: Return File URL / Path
    Django->>DB: Insert Resume Metadata (Status: PENDING)
    Django->>ResumeAI: POST /api/v1/ai/parse {file_url}
    Note right of ResumeAI: Downloads PDF, extracts text,<br/>uses Gemini to structure data.
    ResumeAI-->>Django: Return JSON (Skills, Exp, Edu)
    Django->>DB: Update Resume Data & Status (COMPLETED)
    Django-->>Frontend: 200 OK (Resume Parsed)
    Frontend-->>User: Display Parsed Data
```

### 4.2 Mock Interview Flow (Turn-based)

```mermaid
sequenceDiagram
    actor User
    participant Frontend as React UI
    participant Django as Django Backend
    participant InterviewAI as Interview Service (FastAPI)
    participant DB as PostgreSQL

    User->>Frontend: Speaks Answer (Web Audio API)
    Frontend->>Django: POST /api/v1/interviews/{id}/turn (Audio Blob)
    Django->>InterviewAI: POST /api/v1/ai/interview/turn (Audio Blob)
    Note right of InterviewAI: 1. STT (Whisper)<br/>2. Update state<br/>3. Gemini evaluates & generates next question<br/>4. TTS (Optional)
    InterviewAI-->>Django: Return JSON (Transcription, Feedback, Next Question)
    Django->>DB: Save interaction history
    Django-->>Frontend: 200 OK (Next Question Data)
    Frontend-->>User: Display/Play Next Question
```

## 5. Security Architecture
- **JWT Authentication**: Users authenticate via Django SimpleJWT. The React frontend stores the access token in memory/Context and the refresh token in an HttpOnly, Secure cookie.
- **Service-to-Service**: The Django backend communicates with FastAPI services using a securely injected `INTERNAL_API_KEY`.
- **CORS & CSRF**: Django handles CORS for the specific frontend origin. CSRF validation is applied to session-based routes (if any).
- **Data Privacy**: Resumes are stored in private S3 buckets. Pre-signed URLs are generated by Django for temporary frontend access if necessary.
