## Current Infrastructure Status
- **Docker PostgreSQL status**: Running (Healthy)
- **PostgreSQL host port**: 5433 (Mapped to avoid native 5432 conflict)
- **Redis status**: Running (Healthy)
- **Django migration status**: Fully applied (accounts, admin, auth, contenttypes, sessions)
- **Django check status**: Passed (0 issues)

---\n\n### File: backend/config/settings.py
```text
import os
from pathlib import Path
import environ

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env(
    DEBUG=(bool, True),
    DATABASE_URL=(str, f"sqlite:///{BASE_DIR / 'db.sqlite3'}"),
    REDIS_URL=(str, "redis://127.0.0.1:6379/0")
)
# Take environment variables from .env file if it exists
environ.Env.read_env(os.path.join(BASE_DIR, '.env'))

SECRET_KEY = env('SECRET_KEY', default='django-insecure-mvp-key')
DEBUG = env('DEBUG')
ALLOWED_HOSTS = env.list('ALLOWED_HOSTS', default=['*'])

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    
    # Third-party
    'rest_framework',
    'rest_framework_simplejwt',
    'corsheaders',
    'drf_spectacular',
    
    # Local Apps
    'apps.accounts',
    'apps.skills',
    'apps.resumes',
    'apps.jobs',
    'apps.matching',
    'apps.interviews',
    'apps.career',
]

MIDDLEWARE = [
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'

DATABASES = {
    'default': env.db('DATABASE_URL')
}

AUTH_USER_MODEL = 'accounts.User'

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',},
]

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'UTC'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

CORS_ALLOW_ALL_ORIGINS = True # MVP configuration

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': (
        'rest_framework_simplejwt.authentication.JWTAuthentication',
    ),
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
}

# Celery Configuration
CELERY_BROKER_URL = env('REDIS_URL')
CELERY_RESULT_BACKEND = env('REDIS_URL')
CELERY_ACCEPT_CONTENT = ['json']
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'

```

### File: backend/config/celery.py
```text
import os
from celery import Celery

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

app = Celery('config')
app.config_from_object('django.conf:settings', namespace='CELERY')
app.autodiscover_tasks()

```

### File: backend/core/models/base.py
```text
import uuid
from django.db import models

class TimeStampedUUIDModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True

```

### File: backend/apps/accounts/models.py
```text
from django.contrib.auth.models import AbstractUser
from core.models.base import TimeStampedUUIDModel

class User(AbstractUser, TimeStampedUUIDModel):
    pass

```

### File: docker-compose.yml
```text
version: '3.8'

networks:
  app-network:
    driver: bridge

volumes:
  pgdata:
  redisdata:
  miniodata:

services:
  # --------------------------------------------------------------------------
  # 1. Persistence: PostgreSQL 16 + pgvector
  # --------------------------------------------------------------------------
  postgres-db:
    image: pgvector/pgvector:pg16
    container_name: career-postgres
    restart: unless-stopped
    environment:
      POSTGRES_DB: careerai_db
      POSTGRES_USER: careerai_user
      POSTGRES_PASSWORD: secret_db_password
    ports:
      - "5433:5432"
    volumes:
      - pgdata:/var/lib/postgresql/data
      - ./database/schema.sql:/docker-entrypoint-initdb.d/01-schema.sql
    networks:
      - app-network
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U careerai_user -d careerai_db"]
      interval: 10s
      timeout: 5s
      retries: 5

  # --------------------------------------------------------------------------
  # 2. Cache & Session: Redis 7
  # --------------------------------------------------------------------------
  redis-cache:
    image: redis:7-alpine
    container_name: career-redis
    restart: unless-stopped
    ports:
      - "6379:6379"
    volumes:
      - redisdata:/data
    networks:
      - app-network
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 10s
      timeout: 5s
      retries: 5

  # --------------------------------------------------------------------------
  # 3. Object Storage: MinIO (S3 Emulation for Resumes & Audio)
  # --------------------------------------------------------------------------
  minio-storage:
    image: minio/minio:latest
    container_name: career-minio
    restart: unless-stopped
    command: server /data --console-address ":9001"
    environment:
      MINIO_ROOT_USER: minioadmin
      MINIO_ROOT_PASSWORD: minioadminpassword
    ports:
      - "9000:9000"
      - "9001:9001"
    volumes:
      - miniodata:/data
    networks:
      - app-network
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:9000/minio/health/live"]
      interval: 10s
      timeout: 5s
      retries: 5

  # --------------------------------------------------------------------------
  # 4. AI Microservice 1: Resume Service (Parsing & ATS Analysis)
  # --------------------------------------------------------------------------
  resume-service:
    build:
      context: .
      dockerfile: docker/Dockerfile.resume-service
    container_name: career-resume-service
    restart: unless-stopped
    environment:
      PORT: 8001
      INTERNAL_API_KEY: "secret-internal-key-999"
      GEMINI_API_KEY: "${GEMINI_API_KEY}"
      S3_ENDPOINT: "http://minio-storage:9000"
      S3_ACCESS_KEY: "minioadmin"
      S3_SECRET_KEY: "minioadminpassword"
    ports:
      - "8001:8001"
    depends_on:
      minio-storage:
        condition: service_healthy
    networks:
      - app-network

  # --------------------------------------------------------------------------
  # 5. AI Microservice 2: NLP & Skill Gap Service
  # --------------------------------------------------------------------------
  nlp-service:
    build:
      context: .
      dockerfile: docker/Dockerfile.nlp-service
    container_name: career-nlp-service
    restart: unless-stopped
    environment:
      PORT: 8002
      INTERNAL_API_KEY: "secret-internal-key-999"
      GEMINI_API_KEY: "${GEMINI_API_KEY}"
      DATABASE_URL: "postgresql+asyncpg://careerai_user:secret_db_password@postgres-db:5432/careerai_db"
    ports:
      - "8002:8002"
    depends_on:
      postgres-db:
        condition: service_healthy
    networks:
      - app-network

  # --------------------------------------------------------------------------
  # 6. AI Microservice 3: Interview Service (Whisper STT + Mock FSM)
  # --------------------------------------------------------------------------
  interview-service:
    build:
      context: .
      dockerfile: docker/Dockerfile.interview-service
    container_name: career-interview-service
    restart: unless-stopped
    environment:
      PORT: 8003
      INTERNAL_API_KEY: "secret-internal-key-999"
      GEMINI_API_KEY: "${GEMINI_API_KEY}"
      S3_ENDPOINT: "http://minio-storage:9000"
      S3_ACCESS_KEY: "minioadmin"
      S3_SECRET_KEY: "minioadminpassword"
    ports:
      - "8003:8003"
    depends_on:
      minio-storage:
        condition: service_healthy
    networks:
      - app-network

  # --------------------------------------------------------------------------
  # 7. Core Backend: Django / DRF
  # --------------------------------------------------------------------------
  backend:
    build:
      context: .
      dockerfile: docker/Dockerfile.backend
    container_name: career-backend
    restart: unless-stopped
    environment:
      DJANGO_SETTINGS_MODULE: "config.settings.production"
      SECRET_KEY: "my-super-secret-django-key-with-sufficient-entropy"
      DATABASE_URL: "postgres://careerai_user:secret_db_password@postgres-db:5432/careerai_db"
      REDIS_URL: "redis://redis-cache:6379/0"
      RESUME_SERVICE_URL: "http://resume-service:8001"
      NLP_SERVICE_URL: "http://nlp-service:8002"
      INTERVIEW_SERVICE_URL: "http://interview-service:8003"
      AI_INTERNAL_KEY: "secret-internal-key-999"
      AWS_S3_ENDPOINT_URL: "http://minio-storage:9000"
      AWS_ACCESS_KEY_ID: "minioadmin"
      AWS_SECRET_ACCESS_KEY: "minioadminpassword"
      AWS_STORAGE_BUCKET_NAME: "careerai-assets"
    ports:
      - "8080:8080"
    depends_on:
      postgres-db:
        condition: service_healthy
      redis-cache:
        condition: service_healthy
      minio-storage:
        condition: service_healthy
      resume-service:
        condition: service_healthy
      nlp-service:
        condition: service_healthy
      interview-service:
        condition: service_healthy
    networks:
      - app-network

  # --------------------------------------------------------------------------
  # 8. Frontend Client: React / Next.js
  # --------------------------------------------------------------------------
  frontend:
    build:
      context: .
      dockerfile: docker/Dockerfile.frontend
    container_name: career-frontend
    restart: unless-stopped
    environment:
      NEXT_PUBLIC_API_URL: "http://localhost:8080/api/v1"
    ports:
      - "3000:3000"
    depends_on:
      - backend
    networks:
      - app-network

```

### File: database/schema.sql
```text
-- ============================================================================
-- AI Career & Interview Intelligence Platform
-- PostgreSQL 16 + pgvector Database Schema DDL
-- ============================================================================

-- Enable required extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE EXTENSION IF NOT EXISTS "vector";

-- ============================================================================
-- 1. Custom Enums
-- ============================================================================
DO $$ BEGIN
    CREATE TYPE user_role AS ENUM ('CANDIDATE', 'RECRUITER', 'ADMIN');
EXCEPTION
    WHEN duplicate_object THEN null;
END $$;

DO $$ BEGIN
    CREATE TYPE parsing_status AS ENUM ('PENDING', 'PROCESSING', 'COMPLETED', 'FAILED');
EXCEPTION
    WHEN duplicate_object THEN null;
END $$;

DO $$ BEGIN
    CREATE TYPE skill_category AS ENUM (
        'PROGRAMMING_LANGUAGE',
        'FRAMEWORK',
        'DATABASE',
        'CLOUD_INFRASTRUCTURE',
        'DEVOPS_TOOL',
        'DATA_SCIENCE_AI',
        'TESTING',
        'ARCHITECTURE',
        'METHODOLOGY',
        'SOFT_SKILL'
    );
EXCEPTION
    WHEN duplicate_object THEN null;
END $$;

DO $$ BEGIN
    CREATE TYPE interview_type AS ENUM ('TECHNICAL', 'BEHAVIORAL', 'SYSTEM_DESIGN', 'MIXED');
EXCEPTION
    WHEN duplicate_object THEN null;
END $$;

DO $$ BEGIN
    CREATE TYPE interview_difficulty AS ENUM ('INTERN', 'JUNIOR', 'MID_LEVEL', 'SENIOR', 'STAFF_LEAD');
EXCEPTION
    WHEN duplicate_object THEN null;
END $$;

DO $$ BEGIN
    CREATE TYPE interview_status AS ENUM ('SCHEDULED', 'IN_PROGRESS', 'COMPLETED', 'ABANDONED');
EXCEPTION
    WHEN duplicate_object THEN null;
END $$;

-- ============================================================================
-- 2. Users Table
-- ============================================================================
CREATE TABLE IF NOT EXISTS users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(255) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    first_name VARCHAR(100) NOT NULL,
    last_name VARCHAR(100) NOT NULL,
    role user_role NOT NULL DEFAULT 'CANDIDATE',
    target_title VARCHAR(150),
    experience_level interview_difficulty DEFAULT 'MID_LEVEL',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);

-- ============================================================================
-- 3. Skills Taxonomy & Embedding Store
-- ============================================================================
CREATE TABLE IF NOT EXISTS skills (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(120) NOT NULL UNIQUE,
    canonical_name VARCHAR(120) NOT NULL,
    category skill_category NOT NULL,
    aliases TEXT[] DEFAULT '{}',
    description TEXT,
    -- 384-dimensional vector embedding generated by sentence-transformers/all-MiniLM-L6-v2
    embedding vector(384),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_skills_name ON skills(name);
CREATE INDEX IF NOT EXISTS idx_skills_category ON skills(category);
CREATE INDEX IF NOT EXISTS idx_skills_embedding_hnsw ON skills 
USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64);

-- ============================================================================
-- 4. Resumes Table
-- ============================================================================
CREATE TABLE IF NOT EXISTS resumes (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    file_name VARCHAR(255) NOT NULL,
    storage_url TEXT NOT NULL,
    file_size_bytes BIGINT NOT NULL,
    mime_type VARCHAR(100) NOT NULL,
    status parsing_status NOT NULL DEFAULT 'PENDING',
    raw_text TEXT,
    parsed_json JSONB,
    ats_score NUMERIC(5, 2),
    formatting_score NUMERIC(5, 2),
    keyword_score NUMERIC(5, 2),
    suggestions JSONB DEFAULT '[]',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_resumes_user_id ON resumes(user_id);
CREATE INDEX IF NOT EXISTS idx_resumes_status ON resumes(status);

-- ============================================================================
-- 5. Resume Skills Mapping
-- ============================================================================
CREATE TABLE IF NOT EXISTS resume_skills (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    resume_id UUID NOT NULL REFERENCES resumes(id) ON DELETE CASCADE,
    skill_id UUID NOT NULL REFERENCES skills(id) ON DELETE CASCADE,
    years_of_experience NUMERIC(4, 1),
    proficiency_level VARCHAR(50),
    source_context TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_resume_skill UNIQUE(resume_id, skill_id)
);

CREATE INDEX IF NOT EXISTS idx_resume_skills_resume_id ON resume_skills(resume_id);
CREATE INDEX IF NOT EXISTS idx_resume_skills_skill_id ON resume_skills(skill_id);

-- ============================================================================
-- 6. Job Descriptions Table
-- ============================================================================
CREATE TABLE IF NOT EXISTS job_descriptions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    title VARCHAR(200) NOT NULL,
    company VARCHAR(150),
    location VARCHAR(150),
    seniority_level interview_difficulty DEFAULT 'MID_LEVEL',
    raw_text TEXT NOT NULL,
    parsed_requirements JSONB,
    min_years_experience NUMERIC(4, 1) DEFAULT 0.0,
    salary_range VARCHAR(100),
    embedding vector(384),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_job_descriptions_user ON job_descriptions(user_id);
CREATE INDEX IF NOT EXISTS idx_job_descriptions_title ON job_descriptions(title);
CREATE INDEX IF NOT EXISTS idx_job_descriptions_embedding_hnsw ON job_descriptions 
USING hnsw (embedding vector_cosine_ops) WITH (m = 16, ef_construction = 64);

-- ============================================================================
-- 7. Job Skills Mapping
-- ============================================================================
CREATE TABLE IF NOT EXISTS job_skills (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    job_description_id UUID NOT NULL REFERENCES job_descriptions(id) ON DELETE CASCADE,
    skill_id UUID NOT NULL REFERENCES skills(id) ON DELETE CASCADE,
    is_required BOOLEAN NOT NULL DEFAULT TRUE,
    importance_weight NUMERIC(3, 2) DEFAULT 1.00,
    minimum_years NUMERIC(4, 1) DEFAULT 0.0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_job_skill UNIQUE(job_description_id, skill_id)
);

CREATE INDEX IF NOT EXISTS idx_job_skills_job_id ON job_skills(job_description_id);
CREATE INDEX IF NOT EXISTS idx_job_skills_skill_id ON job_skills(skill_id);

-- ============================================================================
-- 8. Match & Skill Gap Analyses
-- ============================================================================
CREATE TABLE IF NOT EXISTS match_analyses (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    resume_id UUID NOT NULL REFERENCES resumes(id) ON DELETE CASCADE,
    job_description_id UUID NOT NULL REFERENCES job_descriptions(id) ON DELETE CASCADE,
    overall_score NUMERIC(5, 2) NOT NULL,
    hard_skill_score NUMERIC(5, 2) NOT NULL,
    soft_skill_score NUMERIC(5, 2) NOT NULL,
    experience_score NUMERIC(5, 2) NOT NULL,
    matched_skills JSONB NOT NULL DEFAULT '[]',
    adjacent_skills JSONB NOT NULL DEFAULT '[]',
    missing_skills JSONB NOT NULL DEFAULT '[]',
    learning_roadmap JSONB NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_match_analyses_user ON match_analyses(user_id);
CREATE INDEX IF NOT EXISTS idx_match_analyses_resume_job ON match_analyses(resume_id, job_description_id);

-- ============================================================================
-- 9. Interview Sessions Table
-- ============================================================================
CREATE TABLE IF NOT EXISTS interview_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    resume_id UUID REFERENCES resumes(id) ON DELETE SET NULL,
    job_description_id UUID REFERENCES job_descriptions(id) ON DELETE SET NULL,
    interview_type interview_type NOT NULL DEFAULT 'TECHNICAL',
    difficulty interview_difficulty NOT NULL DEFAULT 'MID_LEVEL',
    status interview_status NOT NULL DEFAULT 'SCHEDULED',
    total_turns INT NOT NULL DEFAULT 0,
    overall_score NUMERIC(5, 2),
    technical_score NUMERIC(5, 2),
    communication_score NUMERIC(5, 2),
    feedback_summary TEXT,
    detailed_report JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_interview_sessions_user ON interview_sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_interview_sessions_status ON interview_sessions(status);

-- ============================================================================
-- 10. Interview Turns Table
-- ============================================================================
CREATE TABLE IF NOT EXISTS interview_turns (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id UUID NOT NULL REFERENCES interview_sessions(id) ON DELETE CASCADE,
    turn_order INT NOT NULL,
    question_text TEXT NOT NULL,
    target_competency VARCHAR(150),
    expected_rubric JSONB DEFAULT '{}',
    audio_recording_url TEXT,
    candidate_transcript TEXT,
    duration_seconds INT DEFAULT 0,
    score NUMERIC(5, 2),
    technical_depth_score NUMERIC(5, 2),
    communication_score NUMERIC(5, 2),
    star_breakdown JSONB DEFAULT '{}',
    feedback_json JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_session_turn UNIQUE(session_id, turn_order)
);

CREATE INDEX IF NOT EXISTS idx_interview_turns_session ON interview_turns(session_id);

-- ============================================================================
-- 11. Trigger for Updated_At Timestamping
-- ============================================================================
CREATE OR REPLACE FUNCTION update_timestamp_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = CURRENT_TIMESTAMP;
    RETURN NEW;
END;
$$ language 'plpgsql';

DROP TRIGGER IF EXISTS trg_users_updated_at ON users;
CREATE TRIGGER trg_users_updated_at BEFORE UPDATE ON users FOR EACH ROW EXECUTE PROCEDURE update_timestamp_column();

DROP TRIGGER IF EXISTS trg_resumes_updated_at ON resumes;
CREATE TRIGGER trg_resumes_updated_at BEFORE UPDATE ON resumes FOR EACH ROW EXECUTE PROCEDURE update_timestamp_column();

DROP TRIGGER IF EXISTS trg_job_descriptions_updated_at ON job_descriptions;
CREATE TRIGGER trg_job_descriptions_updated_at BEFORE UPDATE ON job_descriptions FOR EACH ROW EXECUTE PROCEDURE update_timestamp_column();

```

### File: docs/architecture.md
```text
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
- **Extension**: `pgvector` for storing embedding arrays (e.g., 768 or 1536 dimensions).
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

```

### File: docs/database.md
```text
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
- `embedding` (VectorField(dimensions=768)) *// Handled via pgvector.django*
- `created_at` (DateTime)

### `jobs_jobdescription`
- `id` (UUID, Primary Key)
- `user_id` (ForeignKey -> users_user)
- `title` (String)
- `raw_text` (Text)
- `embedding` (VectorField(dimensions=768))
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

All schema changes, including the creation of the `vector` extension and HNSW indexes, are managed by Django's built-in migration system (`python manage.py makemigrations` and `python manage.py migrate`).

We will include an initial raw SQL script (`database/schema.sql`) in the Docker configuration purely to initialize the database user/roles if necessary, but table creation belongs to Django.

```

### File: docs/api.md
```text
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

```

