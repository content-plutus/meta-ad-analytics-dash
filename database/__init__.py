"""
Database package for Meta Ad Scraper

This package provides database connectivity and ORM models for persistent storage
of competitors, scraping jobs, and related metadata.

Architecture:
- Uses SQLAlchemy ORM for database abstraction
- Supports SQLite for local development
- PostgreSQL-ready for production deployment
- Maintains JSON files as archival backup
"""