"""
Storage Manager for Meta Ad Scraper

Coordinates between database storage (metadata, relationships, job tracking) and 
file system storage (raw JSON data, processed files). Provides a unified interface
for data management while maintaining the hybrid storage strategy.

Architecture:
- Database: Competitors, jobs, relationships, metadata
- Files: Raw scraped data, processed analytics, dashboard data
- Coordination: Links database records to files, cleanup, archival
"""

import os
import json
import shutil
import gzip
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
from pathlib import Path

from database.connection import get_db_session
from database.models import ScrapingJob, Competitor
from repositories.job_repository import JobRepository
from repositories.competitor_repository import CompetitorRepository
from config import Config

class StorageManager:
    """Manages hybrid storage between database and file system"""
    
    def __init__(self):
        self.output_dir = Path(Config.OUTPUT_DIR)
        self.archive_dir = self.output_dir / "archive"
        self.backup_dir = self.output_dir / "backups"
        
        # Ensure directories exist
        self.output_dir.mkdir(exist_ok=True)
        self.archive_dir.mkdir(exist_ok=True)
        self.backup_dir.mkdir(exist_ok=True)
    
    def save_scraping_job_data(self, job_id: int, raw_data: List[Dict], 
                              processed_data: Dict = None) -> Tuple[str, str]:
        """
        Save scraping job data with database coordination
        
        Args:
            job_id: Database job ID
            raw_data: Raw scraped ad data
            processed_data: Processed/analyzed data
            
        Returns:
            Tuple of (raw_file_path, processed_file_path)
        """
        with JobRepository() as job_repo:
            job = job_repo.get_by_id(job_id)
            if not job:
                raise ValueError(f"Job {job_id} not found in database")
            
            # Generate filenames
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            raw_filename = f"raw_ads_{timestamp}.json"
            processed_filename = f"processed_ads_{timestamp}.json"
            
            raw_file_path = self.output_dir / raw_filename
            processed_file_path = self.output_dir / processed_filename
            
            # Save raw data
            self._save_json_file(raw_file_path, raw_data, compress_backup=True)
            print(f"✅ Saved raw data: {raw_file_path}")
            
            # Save processed data if provided
            if processed_data:
                self._save_json_file(processed_file_path, processed_data)
                print(f"✅ Saved processed data: {processed_file_path}")
            
            # Update job record with file references
            job_repo.update_job(job_id, {
                'raw_data_file': raw_filename,
                'processed_data_file': processed_filename if processed_data else None
            })
            
            return str(raw_file_path), str(processed_file_path) if processed_data else None
    
    def load_job_data(self, job_id: int) -> Tuple[Optional[List[Dict]], Optional[Dict]]:
        """
        Load job data from files using database metadata
        
        Args:
            job_id: Database job ID
            
        Returns:
            Tuple of (raw_data, processed_data)
        """
        with JobRepository() as job_repo:
            job = job_repo.get_by_id(job_id)
            if not job:
                raise ValueError(f"Job {job_id} not found in database")
            
            raw_data = None
            processed_data = None
            
            # Load raw data
            if job.raw_data_file:
                raw_file_path = self.output_dir / job.raw_data_file
                if raw_file_path.exists():
                    raw_data = self._load_json_file(raw_file_path)
                else:
                    print(f"⚠️  Raw data file not found: {raw_file_path}")
            
            # Load processed data
            if job.processed_data_file:
                processed_file_path = self.output_dir / job.processed_data_file
                if processed_file_path.exists():
                    processed_data = self._load_json_file(processed_file_path)
                else:
                    print(f"⚠️  Processed data file not found: {processed_file_path}")
            
            return raw_data, processed_data
    
    def update_dashboard_data(self, dashboard_data: Dict) -> str:
        """
        Update dashboard data file
        
        Args:
            dashboard_data: Dashboard data to save
            
        Returns:
            Path to saved file
        """
        dashboard_file = self.output_dir / Config.DASHBOARD_DATA_FILE
        
        # Add metadata
        dashboard_data_with_meta = {
            **dashboard_data,
            'last_updated': datetime.now().isoformat(),
            'storage_info': {
                'file_path': str(dashboard_file),
                'managed_by': 'storage_manager'
            }
        }
        
        self._save_json_file(dashboard_file, dashboard_data_with_meta)
        print(f"✅ Updated dashboard data: {dashboard_file}")
        
        return str(dashboard_file)
    
    def cleanup_old_files(self, retention_days: int = 60, archive_old: bool = True) -> Dict[str, int]:
        """
        Clean up old files and optionally archive them
        
        Args:
            retention_days: Number of days to keep files
            archive_old: Whether to archive files before deletion
            
        Returns:
            Dictionary with cleanup statistics
        """
        cutoff_date = datetime.now() - timedelta(days=retention_days)
        stats = {
            'files_archived': 0,
            'files_deleted': 0,
            'orphaned_files': 0,
            'space_freed_mb': 0
        }
        
        # Get all raw data files
        raw_files = list(self.output_dir.glob('raw_ads_*.json'))
        
        with JobRepository() as job_repo:
            # Get all job file references for orphan detection
            jobs = job_repo.get_recent_jobs(limit=1000)  # Get many jobs for comparison
            referenced_files = {job.raw_data_file for job in jobs if job.raw_data_file}
            referenced_files.update({job.processed_data_file for job in jobs if job.processed_data_file})
        
        for file_path in raw_files:
            file_stat = file_path.stat()
            file_modified = datetime.fromtimestamp(file_stat.st_mtime)
            file_size_mb = file_stat.st_size / (1024 * 1024)
            
            # Check if file is old
            if file_modified < cutoff_date:
                if archive_old:
                    # Archive the file
                    archived = self._archive_file(file_path)
                    if archived:
                        stats['files_archived'] += 1
                        stats['space_freed_mb'] += file_size_mb
                else:
                    # Delete the file
                    file_path.unlink()
                    stats['files_deleted'] += 1
                    stats['space_freed_mb'] += file_size_mb
                    print(f"🗑️  Deleted old file: {file_path.name}")
            
            # Check for orphaned files (not referenced in database)
            elif file_path.name not in referenced_files:
                print(f"⚠️  Orphaned file detected: {file_path.name}")
                stats['orphaned_files'] += 1
        
        return stats
    
    def get_storage_statistics(self) -> Dict[str, any]:
        """
        Get comprehensive storage statistics
        
        Returns:
            Dictionary with storage stats
        """
        stats = {
            'directories': {},
            'files': {
                'raw_data_files': 0,
                'processed_files': 0,
                'archived_files': 0,
                'total_files': 0
            },
            'size': {
                'raw_data_mb': 0,
                'processed_data_mb': 0,
                'archived_data_mb': 0,
                'total_mb': 0
            },
            'database': {},
            'health': {
                'orphaned_files': 0,
                'missing_files': 0,
                'integrity_score': 0
            }
        }
        
        # Directory sizes
        for dir_path in [self.output_dir, self.archive_dir, self.backup_dir]:
            if dir_path.exists():
                size_mb = sum(f.stat().st_size for f in dir_path.rglob('*') if f.is_file()) / (1024 * 1024)
                stats['directories'][dir_path.name] = {
                    'size_mb': round(size_mb, 2),
                    'file_count': len(list(dir_path.rglob('*.*')))
                }
        
        # File type analysis
        for pattern, key in [('raw_ads_*.json', 'raw_data_files'),
                            ('processed_ads_*.json', 'processed_files'),
                            ('dashboard_data.json', 'processed_files')]:
            files = list(self.output_dir.glob(pattern))
            count = len(files)
            size_mb = sum(f.stat().st_size for f in files) / (1024 * 1024)
            
            stats['files'][key] += count
            if 'raw' in key:
                stats['size']['raw_data_mb'] += size_mb
            else:
                stats['size']['processed_data_mb'] += size_mb
        
        # Archive statistics
        if self.archive_dir.exists():
            archived_files = list(self.archive_dir.rglob('*.gz'))
            stats['files']['archived_files'] = len(archived_files)
            stats['size']['archived_data_mb'] = sum(f.stat().st_size for f in archived_files) / (1024 * 1024)
        
        # Total calculations
        stats['files']['total_files'] = sum(stats['files'].values())
        stats['size']['total_mb'] = sum(stats['size'].values())
        
        # Database statistics
        with JobRepository() as job_repo:
            job_stats = job_repo.get_jobs_statistics()
            stats['database'] = {
                'total_jobs': job_stats.get('total_jobs', 0),
                'recent_jobs_7_days': job_stats.get('recent_jobs_7_days', 0),
                'total_ads_tracked': job_stats.get('total_ads_scraped', 0)
            }
        
        # Health check
        stats['health'] = self._check_storage_integrity()
        
        # Round numbers for display
        for size_key in stats['size']:
            stats['size'][size_key] = round(stats['size'][size_key], 2)
        
        return stats
    
    def backup_database(self, backup_name: str = None) -> str:
        """
        Create a backup of the SQLite database
        
        Args:
            backup_name: Optional custom backup name
            
        Returns:
            Path to backup file
        """
        if not backup_name:
            backup_name = f"meta_ads_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
        
        db_path = Path("data/meta_ads.db")
        backup_path = self.backup_dir / backup_name
        
        if db_path.exists():
            shutil.copy2(db_path, backup_path)
            print(f"✅ Database backup created: {backup_path}")
            
            # Compress the backup
            compressed_path = backup_path.with_suffix('.db.gz')
            with open(backup_path, 'rb') as f_in:
                with gzip.open(compressed_path, 'wb') as f_out:
                    shutil.copyfileobj(f_in, f_out)
            
            # Remove uncompressed version
            backup_path.unlink()
            print(f"✅ Database backup compressed: {compressed_path}")
            
            return str(compressed_path)
        else:
            raise FileNotFoundError("Database file not found")
    
    def _save_json_file(self, file_path: Path, data: any, compress_backup: bool = False):
        """Save JSON data to file with optional compressed backup"""
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        
        if compress_backup:
            # Create compressed backup in archive directory
            archive_path = self.archive_dir / f"{file_path.stem}.json.gz"
            with open(file_path, 'rb') as f_in:
                with gzip.open(archive_path, 'wb') as f_out:
                    shutil.copyfileobj(f_in, f_out)
    
    def _load_json_file(self, file_path: Path) -> any:
        """Load JSON data from file"""
        with open(file_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    def _archive_file(self, file_path: Path) -> bool:
        """Archive a file by compressing and moving to archive directory"""
        try:
            archive_path = self.archive_dir / f"{file_path.name}.gz"
            
            with open(file_path, 'rb') as f_in:
                with gzip.open(archive_path, 'wb') as f_out:
                    shutil.copyfileobj(f_in, f_out)
            
            # Remove original file
            file_path.unlink()
            print(f"📦 Archived file: {file_path.name} -> {archive_path.name}")
            return True
        except Exception as e:
            print(f"❌ Failed to archive {file_path.name}: {e}")
            return False
    
    def _check_storage_integrity(self) -> Dict[str, any]:
        """Check integrity between database records and files"""
        health = {
            'orphaned_files': 0,
            'missing_files': 0,
            'integrity_score': 0,
            'issues': []
        }
        
        with JobRepository() as job_repo:
            jobs = job_repo.get_recent_jobs(limit=100)
            
            total_references = 0
            missing_files = 0
            
            for job in jobs:
                # Check raw data file
                if job.raw_data_file:
                    total_references += 1
                    file_path = self.output_dir / job.raw_data_file
                    if not file_path.exists():
                        missing_files += 1
                        health['issues'].append(f"Missing raw file for job {job.id}: {job.raw_data_file}")
                
                # Check processed data file
                if job.processed_data_file:
                    total_references += 1
                    file_path = self.output_dir / job.processed_data_file
                    if not file_path.exists():
                        missing_files += 1
                        health['issues'].append(f"Missing processed file for job {job.id}: {job.processed_data_file}")
            
            health['missing_files'] = missing_files
            
            # Calculate integrity score (0-100)
            if total_references > 0:
                health['integrity_score'] = round((1 - missing_files / total_references) * 100, 1)
            else:
                health['integrity_score'] = 100.0
        
        return health

# Global storage manager instance
storage_manager = StorageManager()

# Convenience functions
def save_job_data(job_id: int, raw_data: List[Dict], processed_data: Dict = None) -> Tuple[str, str]:
    """Save job data using the global storage manager"""
    return storage_manager.save_scraping_job_data(job_id, raw_data, processed_data)

def load_job_data(job_id: int) -> Tuple[Optional[List[Dict]], Optional[Dict]]:
    """Load job data using the global storage manager"""
    return storage_manager.load_job_data(job_id)

def update_dashboard(dashboard_data: Dict) -> str:
    """Update dashboard data using the global storage manager"""
    return storage_manager.update_dashboard_data(dashboard_data)

def cleanup_files(retention_days: int = 60, archive_old: bool = True) -> Dict[str, int]:
    """Cleanup old files using the global storage manager"""
    return storage_manager.cleanup_old_files(retention_days, archive_old)

def get_storage_stats() -> Dict[str, any]:
    """Get storage statistics using the global storage manager"""
    return storage_manager.get_storage_statistics()