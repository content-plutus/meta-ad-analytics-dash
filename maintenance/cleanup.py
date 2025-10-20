#!/usr/bin/env python3
"""
Data cleanup utilities for Meta Ad Scraper.

Provides automated and manual cleanup of:
- Old scraping jobs and their data
- Orphaned JSON files 
- Database optimization
- Storage archival
"""

import argparse
import logging
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# Add parent directory to path for imports
sys.path.append(str(Path(__file__).parent.parent))

from database.connection import SessionLocal, engine
from database.models import Competitor, ScrapingJob, JobCompetitor
from repositories.job_repository import JobRepository
from repositories.competitor_repository import CompetitorRepository
from storage_manager import StorageManager
import sqlalchemy as sa


class DataCleanupManager:
    """Manages data cleanup operations for the scraper application."""
    
    def __init__(self):
        self.storage_manager = StorageManager()
        self.logger = logging.getLogger(__name__)
        
    def cleanup_old_jobs(
        self, 
        retention_days: int = 60,
        dry_run: bool = False
    ) -> Dict[str, int]:
        """
        Delete jobs older than retention_days and their associated files.
        
        Args:
            retention_days: Number of days to retain jobs (default: 60)
            dry_run: If True, only report what would be deleted
            
        Returns:
            Dictionary with cleanup statistics
        """
        stats = {
            'jobs_deleted': 0,
            'files_deleted': 0,
            'space_freed_mb': 0.0
        }
        
        cutoff_date = datetime.utcnow() - timedelta(days=retention_days)
        
        with SessionLocal() as session:
            job_repo = JobRepository(session)
            
            # Find old jobs
            old_jobs = session.query(ScrapingJob).filter(
                ScrapingJob.start_time < cutoff_date
            ).all()
            
            self.logger.info(f"Found {len(old_jobs)} jobs older than {retention_days} days")
            
            for job in old_jobs:
                try:
                    # Calculate space freed by associated files
                    space_freed = self._calculate_job_file_size(job.id)
                    stats['space_freed_mb'] += space_freed
                    
                    if not dry_run:
                        # Delete associated files
                        self._delete_job_files(job.id)
                        
                        # Delete job record (cascade will handle JobCompetitor records)
                        session.delete(job)
                        stats['files_deleted'] += 1
                        
                    stats['jobs_deleted'] += 1
                    
                except Exception as e:
                    self.logger.error(f"Error deleting job {job.id}: {e}")
                    
            if not dry_run:
                session.commit()
                self.logger.info(f"Deleted {stats['jobs_deleted']} old jobs")
            else:
                self.logger.info(f"DRY RUN: Would delete {stats['jobs_deleted']} old jobs")
                
        return stats
    
    def cleanup_orphaned_files(self, dry_run: bool = False) -> Dict[str, int]:
        """
        Remove JSON files that don't have corresponding job records.
        
        Args:
            dry_run: If True, only report what would be deleted
            
        Returns:
            Dictionary with cleanup statistics
        """
        stats = {
            'files_deleted': 0,
            'space_freed_mb': 0.0
        }
        
        data_dir = Path('data')
        if not data_dir.exists():
            return stats
            
        # Get all job IDs from database
        with SessionLocal() as session:
            job_ids = {str(job_id[0]) for job_id in session.query(ScrapingJob.id).all()}
        
        # Find JSON files without corresponding jobs
        json_files = list(data_dir.glob('*.json'))
        raw_files = list(data_dir.glob('raw_ads_*.json'))
        
        orphaned_files = []
        
        # Check raw ad files
        for file_path in raw_files:
            filename = file_path.name
            # Extract potential job ID from filename pattern
            # raw_ads_YYYYMMDD_HHMMSS.json or raw_ads_job_<id>.json
            if 'job_' in filename:
                try:
                    job_id_part = filename.split('job_')[1].split('.')[0]
                    if job_id_part not in job_ids:
                        orphaned_files.append(file_path)
                except IndexError:
                    # Couldn't parse job ID, keep file
                    pass
            else:
                # Check if it's an old timestamp-based file without job record
                # These are likely from before job tracking was implemented
                # We can clean them up if they're old enough
                file_age_days = (datetime.now() - datetime.fromtimestamp(file_path.stat().st_mtime)).days
                if file_age_days > 30:  # Only clean files older than 30 days
                    orphaned_files.append(file_path)
        
        # Process orphaned files
        for file_path in orphaned_files:
            try:
                size_mb = file_path.stat().st_size / (1024 * 1024)
                stats['space_freed_mb'] += size_mb
                
                if not dry_run:
                    file_path.unlink()
                    self.logger.info(f"Deleted orphaned file: {file_path}")
                    
                stats['files_deleted'] += 1
                
            except Exception as e:
                self.logger.error(f"Error deleting orphaned file {file_path}: {e}")
        
        if dry_run:
            self.logger.info(f"DRY RUN: Would delete {stats['files_deleted']} orphaned files")
        else:
            self.logger.info(f"Deleted {stats['files_deleted']} orphaned files")
            
        return stats
    
    def vacuum_database(self) -> Dict[str, any]:
        """
        Optimize database performance with VACUUM and ANALYZE operations.
        
        Returns:
            Dictionary with operation results
        """
        stats = {
            'success': True,
            'operations': [],
            'error': None
        }
        
        try:
            with engine.connect() as conn:
                # For SQLite, run VACUUM to reclaim space
                if 'sqlite' in str(engine.url):
                    conn.execute(sa.text("VACUUM;"))
                    stats['operations'].append('VACUUM completed')
                    
                    conn.execute(sa.text("ANALYZE;"))
                    stats['operations'].append('ANALYZE completed')
                    
                    # Get database size info
                    result = conn.execute(sa.text("PRAGMA page_count;")).fetchone()
                    page_count = result[0] if result else 0
                    
                    result = conn.execute(sa.text("PRAGMA page_size;")).fetchone()
                    page_size = result[0] if result else 4096
                    
                    db_size_mb = (page_count * page_size) / (1024 * 1024)
                    stats['database_size_mb'] = round(db_size_mb, 2)
                    
                elif 'postgresql' in str(engine.url):
                    # For PostgreSQL
                    conn.execute(sa.text("VACUUM ANALYZE;"))
                    stats['operations'].append('VACUUM ANALYZE completed')
                    
                self.logger.info("Database optimization completed successfully")
                
        except Exception as e:
            stats['success'] = False
            stats['error'] = str(e)
            self.logger.error(f"Database vacuum failed: {e}")
            
        return stats
    
    def archive_old_files(
        self, 
        retention_days: int = 30,
        dry_run: bool = False
    ) -> Dict[str, int]:
        """
        Archive files older than retention_days to compressed format.
        
        Args:
            retention_days: Files older than this will be archived
            dry_run: If True, only report what would be archived
            
        Returns:
            Dictionary with archival statistics
        """
        return self.storage_manager.archive_old_files(retention_days, dry_run)
    
    def get_cleanup_recommendations(self) -> Dict[str, any]:
        """
        Analyze storage and provide cleanup recommendations.
        
        Returns:
            Dictionary with recommendations and statistics
        """
        recommendations = {
            'actions': [],
            'potential_savings_mb': 0.0,
            'storage_stats': {}
        }
        
        try:
            # Get storage statistics
            storage_stats = self.storage_manager.get_storage_statistics()
            recommendations['storage_stats'] = storage_stats
            
            # Analyze old jobs
            cutoff_date = datetime.utcnow() - timedelta(days=60)
            with SessionLocal() as session:
                old_jobs_count = session.query(ScrapingJob).filter(
                    ScrapingJob.start_time < cutoff_date
                ).count()
                
                if old_jobs_count > 0:
                    recommendations['actions'].append({
                        'action': 'cleanup_old_jobs',
                        'description': f'Delete {old_jobs_count} jobs older than 60 days',
                        'estimated_savings_mb': old_jobs_count * 2.0  # Rough estimate
                    })
                    recommendations['potential_savings_mb'] += old_jobs_count * 2.0
                
                # Check total jobs count
                total_jobs = session.query(ScrapingJob).count()
                if total_jobs > 100:
                    recommendations['actions'].append({
                        'action': 'vacuum_database',
                        'description': 'Optimize database performance with VACUUM',
                        'estimated_savings_mb': 0.0
                    })
            
            # Check for large files that could be archived
            data_dir = Path('data')
            if data_dir.exists():
                large_files = []
                for file_path in data_dir.glob('*.json'):
                    if file_path.stat().st_size > 5 * 1024 * 1024:  # > 5MB
                        large_files.append(file_path)
                
                if large_files:
                    total_size = sum(f.stat().st_size for f in large_files) / (1024 * 1024)
                    recommendations['actions'].append({
                        'action': 'archive_large_files', 
                        'description': f'Archive {len(large_files)} files larger than 5MB',
                        'estimated_savings_mb': total_size * 0.7  # Assume 70% compression
                    })
                    recommendations['potential_savings_mb'] += total_size * 0.7
            
        except Exception as e:
            self.logger.error(f"Error generating recommendations: {e}")
            recommendations['error'] = str(e)
            
        return recommendations
    
    def _calculate_job_file_size(self, job_id: str) -> float:
        """Calculate total file size for a job in MB."""
        total_size = 0
        data_dir = Path('data')
        
        # Look for files associated with this job
        patterns = [
            f'raw_ads_job_{job_id}.json',
            f'processed_job_{job_id}.json'
        ]
        
        for pattern in patterns:
            file_path = data_dir / pattern
            if file_path.exists():
                total_size += file_path.stat().st_size
                
        return total_size / (1024 * 1024)
    
    def _delete_job_files(self, job_id: str):
        """Delete all files associated with a job."""
        data_dir = Path('data')
        
        patterns = [
            f'raw_ads_job_{job_id}.json',
            f'processed_job_{job_id}.json'
        ]
        
        for pattern in patterns:
            file_path = data_dir / pattern
            if file_path.exists():
                file_path.unlink()


def main():
    """Command-line interface for cleanup operations."""
    parser = argparse.ArgumentParser(description='Meta Ad Scraper Data Cleanup Utility')
    
    subparsers = parser.add_subparsers(dest='command', help='Cleanup commands')
    
    # Cleanup old jobs command
    jobs_parser = subparsers.add_parser('jobs', help='Clean up old scraping jobs')
    jobs_parser.add_argument(
        '--retention-days', 
        type=int, 
        default=60,
        help='Number of days to retain jobs (default: 60)'
    )
    jobs_parser.add_argument('--dry-run', action='store_true', help='Show what would be deleted')
    
    # Cleanup orphaned files command
    files_parser = subparsers.add_parser('files', help='Clean up orphaned files')
    files_parser.add_argument('--dry-run', action='store_true', help='Show what would be deleted')
    
    # Database optimization command
    subparsers.add_parser('vacuum', help='Optimize database performance')
    
    # Archive files command
    archive_parser = subparsers.add_parser('archive', help='Archive old files')
    archive_parser.add_argument(
        '--retention-days',
        type=int,
        default=30,
        help='Archive files older than this many days (default: 30)'
    )
    archive_parser.add_argument('--dry-run', action='store_true', help='Show what would be archived')
    
    # Recommendations command
    subparsers.add_parser('recommend', help='Get cleanup recommendations')
    
    # Full cleanup command
    full_parser = subparsers.add_parser('full', help='Run full cleanup (jobs + files + vacuum)')
    full_parser.add_argument(
        '--retention-days',
        type=int,
        default=60,
        help='Number of days to retain data (default: 60)'
    )
    full_parser.add_argument('--dry-run', action='store_true', help='Show what would be done')
    
    args = parser.parse_args()
    
    # Setup logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    cleanup_manager = DataCleanupManager()
    
    if args.command == 'jobs':
        stats = cleanup_manager.cleanup_old_jobs(args.retention_days, args.dry_run)
        print(f"Jobs cleanup completed:")
        print(f"  Jobs deleted: {stats['jobs_deleted']}")
        print(f"  Files deleted: {stats['files_deleted']}")
        print(f"  Space freed: {stats['space_freed_mb']:.2f} MB")
        
    elif args.command == 'files':
        stats = cleanup_manager.cleanup_orphaned_files(args.dry_run)
        print(f"Orphaned files cleanup completed:")
        print(f"  Files deleted: {stats['files_deleted']}")
        print(f"  Space freed: {stats['space_freed_mb']:.2f} MB")
        
    elif args.command == 'vacuum':
        stats = cleanup_manager.vacuum_database()
        print(f"Database optimization completed:")
        print(f"  Success: {stats['success']}")
        for operation in stats['operations']:
            print(f"  {operation}")
        if 'database_size_mb' in stats:
            print(f"  Database size: {stats['database_size_mb']} MB")
        if 'error' in stats and stats['error']:
            print(f"  Error: {stats['error']}")
            
    elif args.command == 'archive':
        stats = cleanup_manager.archive_old_files(args.retention_days, args.dry_run)
        print(f"File archival completed:")
        print(f"  Files archived: {stats.get('files_archived', 0)}")
        print(f"  Space saved: {stats.get('space_saved_mb', 0):.2f} MB")
        
    elif args.command == 'recommend':
        recommendations = cleanup_manager.get_cleanup_recommendations()
        print("Cleanup Recommendations:")
        print(f"  Potential savings: {recommendations['potential_savings_mb']:.2f} MB")
        
        for action in recommendations['actions']:
            print(f"\n  Action: {action['action']}")
            print(f"    Description: {action['description']}")
            print(f"    Estimated savings: {action['estimated_savings_mb']:.2f} MB")
            
    elif args.command == 'full':
        print("Running full cleanup...")
        
        # Clean old jobs
        job_stats = cleanup_manager.cleanup_old_jobs(args.retention_days, args.dry_run)
        print(f"Jobs: {job_stats['jobs_deleted']} deleted, {job_stats['space_freed_mb']:.2f} MB freed")
        
        # Clean orphaned files
        file_stats = cleanup_manager.cleanup_orphaned_files(args.dry_run)
        print(f"Files: {file_stats['files_deleted']} deleted, {file_stats['space_freed_mb']:.2f} MB freed")
        
        # Vacuum database (only if not dry run)
        if not args.dry_run:
            vacuum_stats = cleanup_manager.vacuum_database()
            print(f"Database: {'optimized' if vacuum_stats['success'] else 'failed'}")
            
        total_freed = job_stats['space_freed_mb'] + file_stats['space_freed_mb']
        print(f"\nTotal space freed: {total_freed:.2f} MB")
        
    else:
        parser.print_help()


if __name__ == '__main__':
    main()