# Database Schema

This document describes the database schema used by Meta Ad Scraper.

## Tables

### competitors
- id (PK, int)
- page_id (string, unique, indexed)
- name (string)
- facebook_url (text, nullable)
- category (string, default: Unknown)
- priority (string: high|medium|low, default: medium)
- active (boolean, default: true)
- created_at (datetime)
- updated_at (datetime)

### scraping_jobs
- id (PK, int)
- status (string: running|completed|failed|cancelled)
- start_time (datetime, indexed)
- end_time (datetime, nullable)
- progress (int 0-100)
- message (text)
- total_ads (int)
- competitors_count (int)
- config_json (json)
- error_message (text)
- raw_data_file (string)
- processed_data_file (string)
- created_by (string)
- created_at (datetime)

### job_competitors
- id (PK, int)
- job_id (FK -> scraping_jobs.id, on delete cascade)
- competitor_id (FK -> competitors.id, on delete cascade)
- ads_scraped (int)
- status (string: pending|scraping|completed|failed)
- error_message (text)
- created_at (datetime)

## Relationships
- scraping_jobs 1..N job_competitors
- competitors 1..N job_competitors

## Indices
- competitors.page_id (unique)
- competitors.active (index)
- scraping_jobs.status (index)
- scraping_jobs.start_time (index)

## Notes
- All timestamps are timezone-aware where supported by the database.
- Raw and processed data are stored as files; DB stores references.
- Schema is compatible with SQLite and PostgreSQL via SQLAlchemy.
