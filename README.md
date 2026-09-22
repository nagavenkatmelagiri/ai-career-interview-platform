# AI Career & Interview Intelligence Platform

![Status](https://img.shields.io/badge/Status-Architecture_Phase-blue)
![Frontend](https://img.shields.io/badge/Frontend-React%20%7C%20Next.js-61DAFB)
![Backend](https://img.shields.io/badge/Backend-Django%20%7C%20DRF-092E20)
![AI Services](https://img.shields.io/badge/AI_Services-FastAPI%20%7C%20Python-009688)
![Database](https://img.shields.io/badge/Database-PostgreSQL%20%7C%20pgvector-336791)
![LLM](https://img.shields.io/badge/LLM-Gemini%201.5-FF6F00)

A portfolio-quality AI platform designed to analyze resumes, compare against job descriptions, identify skill gaps, and provide an interactive AI-powered mock interview system.

## Project Structure

```text
ai-career-interview-platform/
│
├── frontend/             # React/Next.js UI
├── backend/              # Core Django API Gateway
├── ai-services/          # Python/FastAPI AI Microservices
│   ├── resume-service/   # Document Parsing & Analysis
│   ├── nlp-service/      # Embedding generation & RAG
│   └── interview-service/# Voice Processing & Chat
├── database/             # Schema definitions and migrations
├── docs/                 # Architectural documentation
├── docker/               # Dockerfiles for all services
├── docker-compose.yml    # Unified local deployment
└── README.md
```

## Documentation

Comprehensive architecture documentation is maintained in the `docs/` directory:

1. [Architecture Overview](docs/architecture.md) - C4 Models, Tech Stack, and Sequence Diagrams
2. [REST APIs](docs/api.md) - API specifications and communication protocols
3. [Database Schema](docs/database.md) - Entity definitions and Vector storage strategy

## Development Setup

*Note: Application code is currently pending implementation.*

Once implemented, the full stack can be started via Docker Compose:

```bash
docker-compose up --build
```
