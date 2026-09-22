-- ============================================================================
-- AI Career & Interview Intelligence Platform
-- PostgreSQL 16 + pgvector Database Schema DDL
-- ============================================================================

-- Enable required extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE EXTENSION IF NOT EXISTS "vector";

-- Application tables and ENUMs are now strictly managed by Django Migrations.
