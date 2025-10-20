"""
Data migration script for Meta Ad Scraper

This script migrates existing data from the file-based system to the new database:
1. Import competitors from config.py to competitors table
2. Create historical job records from existing JSON files
3. Preserve timestamps and relationships where possible

Usage:
    python -m database.migrate_data
    
    Options:
    --dry-run: Preview migration without making changes
    --force: Overwrite existing data
"""

import os
import json
import argparse
from datetime import datetime, timezone
from typing import List, Dict, Optional
from pathlib import Path

from database.connection import get_db_session, init_database
from database.models import Competitor, ScrapingJob, JobCompetitor

def migrate_competitors_from_config() -> int:
    """
    Migrate competitors from config.py to database
    
    Returns:
        int: Number of competitors migrated
    """
    db = get_db_session()
    migrated_count = 0
    
    try:
        # Import config to get hardcoded competitors
        from config import Config
        
        print("🔄 Migrating competitors from config.py...")
        
        for config_comp in Config.COMPETITORS:
            # Check if competitor already exists
            existing = db.query(Competitor).filter(
                Competitor.page_id == config_comp.page_id
            ).first()
            
            if existing:
                print(f"   ⚠️  Competitor '{config_comp.name}' already exists (page_id: {config_comp.page_id})")
                continue
            
            # Create new competitor record
            db_competitor = Competitor(
                page_id=config_comp.page_id,
                name=config_comp.name,
                facebook_url=config_comp.facebook_url,
                category=config_comp.category,
                priority=config_comp.priority,
                active=config_comp.active
            )
            
            db.add(db_competitor)
            migrated_count += 1
            print(f"   ✅ Migrated: {config_comp.name} (category: {config_comp.category})")
        
        db.commit()
        print(f"✅ Competitor migration complete: {migrated_count} competitors added")
        return migrated_count
        
    except Exception as e:
        db.rollback()
        print(f"❌ Error migrating competitors: {e}")
        raise e
    finally:
        db.close()

def parse_raw_data_filename(filename: str) -> Optional[datetime]:
    """
    Parse timestamp from raw data filename
    
    Args:
        filename: Raw data file name (e.g., 'raw_ads_20251019_093604.json')
        
    Returns:
        datetime object or None if parsing fails
    """
    try:
        # Extract timestamp from filename: raw_ads_YYYYMMDD_HHMMSS.json
        if not filename.startswith('raw_ads_') or not filename.endswith('.json'):
            return None
            
        timestamp_part = filename[8:-5]  # Remove 'raw_ads_' prefix and '.json' suffix
        
        if '_' not in timestamp_part:
            return None
            
        date_part, time_part = timestamp_part.split('_', 1)
        
        # Parse YYYYMMDD_HHMMSS format
        timestamp_str = f"{date_part}_{time_part}"
        return datetime.strptime(timestamp_str, "%Y%m%d_%H%M%S").replace(tzinfo=timezone.utc)
        
    except (ValueError, IndexError):
        return None

def analyze_raw_data_file(filepath: str) -> Dict:
    """
    Analyze raw data file to extract job metadata
    
    Args:
        filepath: Path to raw JSON file
        
    Returns:
        dict: Job metadata including ad count, competitors, etc.
    """
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        if not isinstance(data, list):
            return {"error": "Data is not a list", "ads_count": 0}
        
        # Analyze ads data
        total_ads = len(data)
        competitor_page_ids = set()
        competitor_names = {}
        
        for ad in data:
            page_id = ad.get('page_id')
            if page_id:
                competitor_page_ids.add(page_id)
                # Try to get competitor name
                page_name = ad.get('page_name') or ad.get('snapshot', {}).get('page_name')
                if page_name:
                    competitor_names[page_id] = page_name
        
        return {
            "ads_count": total_ads,
            "competitor_page_ids": list(competitor_page_ids),
            "competitor_names": competitor_names,
            "competitors_count": len(competitor_page_ids)
        }
        
    except Exception as e:
        return {"error": str(e), "ads_count": 0}

def create_historical_job_from_file(filepath: str, db_session) -> Optional[ScrapingJob]:
    """
    Create a historical job record from raw data file
    
    Args:
        filepath: Path to raw JSON file
        db_session: Database session
        
    Returns:
        ScrapingJob instance or None if creation fails
    """
    filename = os.path.basename(filepath)
    
    # Parse timestamp from filename
    start_time = parse_raw_data_filename(filename)
    if not start_time:
        print(f"   ⚠️  Could not parse timestamp from {filename}")
        return None
    
    # Analyze file content
    metadata = analyze_raw_data_file(filepath)
    if metadata.get("error"):
        print(f"   ❌ Error analyzing {filename}: {metadata['error']}")
        return None
    
    # Check if job already exists for this file
    existing_job = db_session.query(ScrapingJob).filter(
        ScrapingJob.raw_data_file == filename
    ).first()
    
    if existing_job:
        print(f"   ⚠️  Job for {filename} already exists (ID: {existing_job.id})")
        return existing_job
    
    # Create job record
    job = ScrapingJob(
        status='completed',  # Historical jobs are completed
        start_time=start_time,
        end_time=start_time,  # We don't have end time, use start time
        progress=100,
        message=f'Historical job created from {filename}',
        total_ads=metadata['ads_count'],
        competitors_count=metadata['competitors_count'],
        config_json={
            'historical_migration': True,
            'source_file': filename,
            'competitors_found': metadata['competitor_page_ids']
        },
        raw_data_file=filename,
        created_by='migration_script'
    )
    
    db_session.add(job)
    db_session.flush()  # Get job ID
    
    # Link competitors to job
    linked_competitors = 0
    for page_id in metadata['competitor_page_ids']:
        # Find competitor in database
        competitor = db_session.query(Competitor).filter(
            Competitor.page_id == page_id
        ).first()
        
        if competitor:
            job_competitor = JobCompetitor(
                job_id=job.id,
                competitor_id=competitor.id,
                ads_scraped=metadata['ads_count'] // metadata['competitors_count'],  # Rough estimate
                status='completed'
            )
            db_session.add(job_competitor)
            linked_competitors += 1
        else:
            print(f"   ⚠️  Competitor with page_id {page_id} not found in database")
    
    print(f"   ✅ Created job for {filename}: {metadata['ads_count']} ads, {linked_competitors} competitors")
    return job

def migrate_historical_jobs_from_files(data_dir: str = "data") -> int:
    """
    Create historical job records from existing raw data files
    
    Args:
        data_dir: Directory containing raw data files
        
    Returns:
        int: Number of jobs created
    """
    db = get_db_session()
    jobs_created = 0
    
    try:
        print("🔄 Creating historical jobs from raw data files...")
        
        if not os.path.exists(data_dir):
            print(f"   ⚠️  Data directory '{data_dir}' does not exist")
            return 0
        
        # Find all raw data files
        raw_files = []
        for filename in os.listdir(data_dir):
            if filename.startswith('raw_ads_') and filename.endswith('.json'):
                filepath = os.path.join(data_dir, filename)
                raw_files.append(filepath)
        
        if not raw_files:
            print("   ℹ️  No raw data files found")
            return 0
        
        # Sort files by timestamp (oldest first)
        raw_files.sort()
        
        print(f"   📁 Found {len(raw_files)} raw data files")
        
        # Create job records
        for filepath in raw_files:
            job = create_historical_job_from_file(filepath, db)
            if job:
                jobs_created += 1
        
        db.commit()
        print(f"✅ Historical job migration complete: {jobs_created} jobs created")
        return jobs_created
        
    except Exception as e:
        db.rollback()
        print(f"❌ Error migrating historical jobs: {e}")
        raise e
    finally:
        db.close()

def run_full_migration(dry_run: bool = False, force: bool = False):
    """
    Run complete data migration
    
    Args:
        dry_run: Preview migration without making changes
        force: Overwrite existing data
    """
    if dry_run:
        print("🔍 DRY RUN MODE - No changes will be made")
    
    print("=" * 60)
    print("🚀 Starting Meta Ad Scraper Data Migration")
    print("=" * 60)
    
    if not dry_run:
        # Initialize database
        print("🏗️  Initializing database...")
        if not init_database():
            print("❌ Database initialization failed. Aborting migration.")
            return False
    
    try:
        # Step 1: Migrate competitors
        if not dry_run:
            competitors_migrated = migrate_competitors_from_config()
        else:
            from config import Config
            competitors_migrated = len(Config.COMPETITORS)
            print(f"🔍 [DRY RUN] Would migrate {competitors_migrated} competitors from config.py")
        
        # Step 2: Create historical jobs
        if not dry_run:
            jobs_created = migrate_historical_jobs_from_files()
        else:
            data_dir = "data"
            raw_files = []
            if os.path.exists(data_dir):
                raw_files = [f for f in os.listdir(data_dir) 
                           if f.startswith('raw_ads_') and f.endswith('.json')]
            jobs_created = len(raw_files)
            print(f"🔍 [DRY RUN] Would create {jobs_created} historical jobs from raw files")
        
        print("\n" + "=" * 60)
        print("✅ MIGRATION SUMMARY")
        print("=" * 60)
        print(f"Competitors migrated: {competitors_migrated}")
        print(f"Historical jobs created: {jobs_created}")
        print("=" * 60)
        
        if not dry_run:
            print("✅ Migration completed successfully!")
            print("\n🎯 Next steps:")
            print("1. Test database connection: python -c \"from database.connection import test_connection; test_connection()\"")
            print("2. Update app.py to use database for competitor management")
            print("3. Test UI functionality with persistent data")
        else:
            print("🔍 Dry run completed. Use --force to execute migration.")
        
        return True
        
    except Exception as e:
        print(f"\n❌ Migration failed: {e}")
        return False

def main():
    """Command line interface for migration script"""
    parser = argparse.ArgumentParser(description="Migrate Meta Ad Scraper data to database")
    parser.add_argument('--dry-run', action='store_true', help='Preview migration without making changes')
    parser.add_argument('--force', action='store_true', help='Execute migration (overwrite existing data)')
    
    args = parser.parse_args()
    
    if args.dry_run:
        run_full_migration(dry_run=True)
    elif args.force:
        run_full_migration(dry_run=False, force=True)
    else:
        print("ℹ️  Use --dry-run to preview migration or --force to execute it")
        print("Example: python -m database.migrate_data --dry-run")

if __name__ == "__main__":
    main()