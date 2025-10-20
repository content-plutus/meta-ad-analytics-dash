# Deployment Guide

This document explains how to run Meta Ad Scraper in development and production, configure the database, perform backups, and migrate from SQLite to PostgreSQL.

## Quick Start (Local Dev)

- Python 3.8+
- Create venv and install requirements
- Copy .env.example to .env
- Run: `python app.py` (serves http://localhost:8080)

## Environment Variables

- APIFY_API_TOKEN: Required (Apify access)
- GEMINI_API_KEY: Optional
- DATABASE_URL:
  - SQLite (default): `sqlite:///data/meta_ads.db`
  - PostgreSQL: `postgresql://user:password@host:5432/dbname`

## Running in Production

Option A: Gunicorn (simple)
- Install (already in requirements): gunicorn
- Command: `gunicorn -w 4 -b 0.0.0.0:8080 app:app`
- Put behind Nginx/Apache (optional)

Option B: Systemd service (Linux)
- Create a service to run the above command on boot

## Database: SQLite → PostgreSQL Migration

When to migrate:
- Multi-user access (2+ users)
- Remote deployment and scalability
- Better concurrency and reliability

Steps:
1) Prepare PostgreSQL
- Create database and user
- Note the connection string (DATABASE_URL)

2) Set DATABASE_URL
- Update `.env` with your Postgres URL

3) Initialize schema
- The app will auto-create tables on first start

4) Migrate existing data (two options)
- Option 1: Fresh start (recommended for pilots)
  - Keep SQLite for archival; start new jobs on Postgres
- Option 2: Manual migration
  - Use a tool like `sqlite3 .dump` + custom scripts, or `pgloader`
  - Ensure tables: competitors, scraping_jobs, job_competitors

Example pgloader command:
```
LOAD DATABASE
     FROM sqlite:///data/meta_ads.db
     INTO postgresql://user:password@host:5432/dbname
;
```

## Backups & Restore

SQLite Backups:
- API: `POST /api/storage/backup` (creates gzip backup in data/backups/)
- Manual: copy `data/meta_ads.db` while app is stopped

PostgreSQL Backups:
- Use `pg_dump` and `pg_restore` or managed service backups

Restore:
- SQLite: replace `data/meta_ads.db` with backup, restart app
- Postgres: `pg_restore` to target database

## Maintenance & Cleanup

CLI:
- `python maintenance/cleanup.py recommend` (suggestions)
- `python maintenance/cleanup.py full --retention-days 60` (jobs + files + vacuum)

API:
- `POST /api/maintenance/cleanup` with body `{ "type": "full", "retention_days": 60 }`
- `GET /api/maintenance/recommendations`

## Security & Secrets

- Store secrets in `.env`, do not commit
- Use environment variables in production
- Restrict API access (add auth) if exposed publicly

## Logging & Monitoring

- Use reverse proxy logs and gunicorn logs
- Add app-level logging as needed
- Monitor disk usage of `data/` and DB size

## Troubleshooting

- DB init failures: verify `DATABASE_URL`, network, and credentials
- Permission errors: ensure `data/` and subdirs are writable
- Slow jobs: reduce competitors or ads per run; check Apify rate limits
