# Database Migration Notes

## Current Architecture (Pre-Migration)

### Data Storage
- **Competitors**: Hardcoded in `config.py` as list of dataclass objects
  - Added via API but only persisted in memory (lost on server restart)
  - 3 current competitors: VG Learning Destination, Imarticus Learning, Unacademy
- **Scraped Data**: JSON files in `data/` directory
  - Format: `raw_ads_YYYYMMDD_HHMMSS.json` (~1MB each)
  - Processed data: `processed_ads_data.json`, `dashboard_data.json`
- **Job History**: In-memory dictionary `scraping_status` (lost on restart)
  - No persistence of job metadata or history

### Key Issues
1. **Competitor Persistence**: Added competitors disappear after server restart
2. **No Job History**: "Recent Jobs" section in UI has placeholder only
3. **Manual Data Management**: No automated cleanup of old files
4. **No Relationships**: Cannot link ads to specific jobs or track job metadata

### Files Overview
- `app.py`: Main Flask application with API endpoints
- `config.py`: Configuration and competitor definitions
- `enhanced_scraper.py`: Apify integration and scraping logic
- `data_processor.py`: Data processing and analytics generation
- `templates/`: Jinja2 templates for web UI
- `data/`: JSON data files

## Target Architecture (Post-Migration)

### Database Design (SQLite initially, PostgreSQL ready)
- **competitors** table: Persistent competitor management
- **scraping_jobs** table: Job history and metadata
- **job_competitors** table: Many-to-many relationship
- **Optional ad_metadata** table: Structured ad data if needed

### Hybrid Storage Strategy
- **Database**: Metadata, relationships, job history
- **JSON Files**: Raw ad data backup and archival
- **Processed Files**: Dashboard data for quick loading

### Benefits
- ✅ Competitors persist across server restarts
- ✅ Complete job history with searchable metadata
- ✅ Automated data cleanup and maintenance
- ✅ Clear relationships between jobs, competitors, and ads
- ✅ Easy migration path to PostgreSQL for production

## Rollback Strategy

### Quick Rollback (if migration fails)
```bash
# Revert to pre-migration state
git checkout v1.0-file-based

# Or use backup branch
git checkout pre-database-migration
```

### Partial Rollback (database issues only)
```bash
# Keep current code but disable database
# Set USE_DATABASE=False in config.py
# App will fallback to file-based storage
```

## Migration Timeline
- **Phase 1-3**: Infrastructure and database setup (1-2 hours)
- **Phase 4-5**: Competitor and job management (2-3 hours)  
- **Phase 6-7**: UI updates and storage coordination (2 hours)
- **Phase 8-10**: Maintenance, testing, documentation (1-2 hours)
- **Total**: ~6-8 hours of development time

## Testing Strategy
1. **Unit Tests**: Database CRUD operations
2. **Integration Tests**: Full scraping workflow with database
3. **UI Testing**: Verify persistent competitors and job history
4. **Restart Testing**: Confirm data persists after server restart
5. **Migration Testing**: Validate data import from existing files

## Production Deployment Notes
- SQLite works well for single-user local development
- For multi-user production: migrate to PostgreSQL/Supabase
- Connection string change: `sqlite:///` → `postgresql://`
- No code changes needed thanks to SQLAlchemy abstraction

---

**Migration Start Date**: 2025-01-20  
**Current State Commit**: 5fc7fe3  
**Backup Tag**: v1.0-file-based  
**Backup Branch**: pre-database-migration