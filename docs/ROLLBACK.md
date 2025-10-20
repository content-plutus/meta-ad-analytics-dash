# Rollback & Recovery Procedures

This document explains how to safely roll back changes and recover the system in case of issues.

## Rollback Scenarios

1) Application Changes (Code-level)
- Use Git to revert to previous commit or branch
- Recommended: keep a stable tag (e.g., v1.0-file-based)

2) Database Issues (SQLite)
- Restore from latest backup
- Replace `data/meta_ads.db` with backup copy
- Restart application

3) Database Issues (PostgreSQL)
- Use `pg_restore` to restore from dump file
- Confirm user privileges and connection settings

## Procedures

### A. Code Rollback (Git)
- Identify the stable commit/branch
- `git checkout <stable-branch-or-tag>`
- Verify locally before deploying

### B. SQLite Restore
- Stop the application
- Copy backup from `data/backups/<file>.db.gz`
- Decompress: `gunzip <file>.db.gz`
- Replace `data/meta_ads.db`
- Start the application

### C. PostgreSQL Restore
- Create a new database (optional)
- Run `pg_restore` with appropriate flags
- Update `DATABASE_URL` if database name/host changed

## Preventive Measures
- Schedule regular backups (see docs/DEPLOYMENT.md)
- Use retention policies for files and jobs (maintenance CLI)
- Keep schema changes backward-compatible when possible

## Verification After Rollback
- Run `python test_system_validation.py`
- Verify API endpoints respond (health check via storage stats)
- Perform a small scraping run to confirm end-to-end flow
