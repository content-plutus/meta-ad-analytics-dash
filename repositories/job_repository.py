"""
Job Repository

Provides CRUD operations for scraping job data with database persistence.
Handles job lifecycle management, progress tracking, and history.
"""

from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from sqlalchemy import func, desc

from database.models import ScrapingJob, JobCompetitor, Competitor
from database.connection import get_db_session

class JobRepository:
    """Repository for scraping job database operations"""
    
    def __init__(self, db_session: Session = None):
        """
        Initialize repository
        
        Args:
            db_session: Optional database session. If not provided, creates new session.
        """
        self.db = db_session or get_db_session()
        self._owns_session = db_session is None
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self._owns_session and self.db:
            self.db.close()
    
    def create_job(self, job_data: Dict[str, Any], competitor_ids: List[int] = None) -> ScrapingJob:
        """
        Create new scraping job
        
        Args:
            job_data: Dictionary with job fields
            competitor_ids: List of competitor IDs to link to this job
            
        Returns:
            Created ScrapingJob model
        """
        # Create job record
        job = ScrapingJob(
            status=job_data.get('status', 'pending'),
            start_time=job_data.get('start_time', datetime.utcnow()),
            progress=job_data.get('progress', 0),
            message=job_data.get('message', 'Job created'),
            competitors_count=len(competitor_ids) if competitor_ids else 0,
            config_json=job_data.get('config_json', {}),
            created_by=job_data.get('created_by', 'system')
        )
        
        self.db.add(job)
        self.db.flush()  # Get job ID without committing
        
        # Link competitors to job
        if competitor_ids:
            for comp_id in competitor_ids:
                job_competitor = JobCompetitor(
                    job_id=job.id,
                    competitor_id=comp_id,
                    status='pending'
                )
                self.db.add(job_competitor)
        
        self.db.commit()
        self.db.refresh(job)
        
        return job
    
    def get_by_id(self, job_id: int) -> Optional[ScrapingJob]:
        """
        Get job by ID
        
        Args:
            job_id: Database ID of job
            
        Returns:
            ScrapingJob model or None if not found
        """
        return self.db.query(ScrapingJob).filter(ScrapingJob.id == job_id).first()
    
    def get_current_running_job(self) -> Optional[ScrapingJob]:
        """
        Get currently running job (if any)
        
        Returns:
            ScrapingJob model or None if no running job
        """
        return self.db.query(ScrapingJob)\
            .filter(ScrapingJob.status == 'running')\
            .first()
    
    def update_job(self, job_id: int, update_data: Dict[str, Any]) -> Optional[ScrapingJob]:
        """
        Update existing job
        
        Args:
            job_id: Database ID of job
            update_data: Dictionary with fields to update
            
        Returns:
            Updated ScrapingJob model or None if not found
        """
        job = self.get_by_id(job_id)
        if not job:
            return None
        
        # Update allowed fields
        allowed_fields = [
            'status', 'end_time', 'progress', 'message', 'total_ads',
            'error_message', 'raw_data_file', 'processed_data_file'
        ]
        
        for field in allowed_fields:
            if field in update_data:
                setattr(job, field, update_data[field])
        
        # Auto-set end_time if job is completed or failed
        if update_data.get('status') in ['completed', 'failed', 'cancelled']:
            if not job.end_time:
                job.end_time = datetime.utcnow()
        
        self.db.commit()
        self.db.refresh(job)
        
        return job
    
    def update_job_competitor(self, job_id: int, competitor_id: int, 
                            update_data: Dict[str, Any]) -> Optional[JobCompetitor]:
        """
        Update job-competitor relationship
        
        Args:
            job_id: Database ID of job
            competitor_id: Database ID of competitor
            update_data: Dictionary with fields to update
            
        Returns:
            Updated JobCompetitor model or None if not found
        """
        job_comp = self.db.query(JobCompetitor)\
            .filter(JobCompetitor.job_id == job_id)\
            .filter(JobCompetitor.competitor_id == competitor_id)\
            .first()
        
        if not job_comp:
            return None
        
        # Update allowed fields
        allowed_fields = ['ads_scraped', 'status', 'error_message']
        for field in allowed_fields:
            if field in update_data:
                setattr(job_comp, field, update_data[field])
        
        self.db.commit()
        self.db.refresh(job_comp)
        
        return job_comp
    
    def get_recent_jobs(self, limit: int = 10, include_competitors: bool = True) -> List[ScrapingJob]:
        """
        Get recent scraping jobs
        
        Args:
            limit: Maximum number of jobs to return
            include_competitors: Whether to include competitor relationships
            
        Returns:
            List of ScrapingJob models
        """
        query = self.db.query(ScrapingJob)\
            .order_by(desc(ScrapingJob.start_time))\
            .limit(limit)
        
        return query.all()
    
    def get_jobs_by_status(self, status: str, limit: int = None) -> List[ScrapingJob]:
        """
        Get jobs by status
        
        Args:
            status: Job status ('running', 'completed', 'failed', 'cancelled')
            limit: Maximum number of jobs to return
            
        Returns:
            List of ScrapingJob models
        """
        query = self.db.query(ScrapingJob)\
            .filter(ScrapingJob.status == status)\
            .order_by(desc(ScrapingJob.start_time))
        
        if limit:
            query = query.limit(limit)
        
        return query.all()
    
    def get_jobs_by_date_range(self, start_date: datetime, end_date: datetime = None) -> List[ScrapingJob]:
        """
        Get jobs within date range
        
        Args:
            start_date: Start of date range
            end_date: End of date range (defaults to now)
            
        Returns:
            List of ScrapingJob models
        """
        if not end_date:
            end_date = datetime.utcnow()
        
        return self.db.query(ScrapingJob)\
            .filter(ScrapingJob.start_time >= start_date)\
            .filter(ScrapingJob.start_time <= end_date)\
            .order_by(desc(ScrapingJob.start_time))\
            .all()
    
    def get_jobs_statistics(self) -> Dict[str, Any]:
        """
        Get job statistics
        
        Returns:
            Dictionary with job stats
        """
        total_jobs = self.db.query(ScrapingJob).count()
        
        # Status breakdown
        status_counts = self.db.query(ScrapingJob.status, func.count(ScrapingJob.id))\
            .group_by(ScrapingJob.status)\
            .all()
        
        # Recent activity (last 7 days)
        week_ago = datetime.utcnow() - timedelta(days=7)
        recent_jobs = self.db.query(ScrapingJob)\
            .filter(ScrapingJob.start_time >= week_ago)\
            .count()
        
        # Average job duration for completed jobs
        completed_jobs = self.db.query(ScrapingJob)\
            .filter(ScrapingJob.status == 'completed')\
            .filter(ScrapingJob.end_time.isnot(None))\
            .all()
        
        avg_duration_minutes = None
        if completed_jobs:
            durations = []
            for job in completed_jobs:
                if job.duration_minutes:
                    durations.append(job.duration_minutes)
            if durations:
                avg_duration_minutes = sum(durations) / len(durations)
        
        # Total ads scraped
        total_ads = self.db.query(func.sum(ScrapingJob.total_ads))\
            .filter(ScrapingJob.total_ads.isnot(None))\
            .scalar() or 0
        
        return {
            'total_jobs': total_jobs,
            'status_breakdown': dict(status_counts),
            'recent_jobs_7_days': recent_jobs,
            'avg_duration_minutes': round(avg_duration_minutes, 1) if avg_duration_minutes else None,
            'total_ads_scraped': total_ads,
            'last_job_time': self._get_last_job_time()
        }
    
    def _get_last_job_time(self) -> Optional[str]:
        """Get timestamp of most recent job"""
        last_job = self.db.query(ScrapingJob)\
            .order_by(desc(ScrapingJob.start_time))\
            .first()
        
        if last_job:
            return last_job.start_time.isoformat()
        return None
    
    def cleanup_old_jobs(self, days: int = 60) -> int:
        """
        Delete jobs older than specified days
        
        Args:
            days: Number of days to keep
            
        Returns:
            Number of jobs deleted
        """
        cutoff_date = datetime.utcnow() - timedelta(days=days)
        
        deleted_count = self.db.query(ScrapingJob)\
            .filter(ScrapingJob.start_time < cutoff_date)\
            .delete()
        
        self.db.commit()
        return deleted_count
    
    def delete_job(self, job_id: int) -> bool:
        """
        Delete job by ID (cascades to job_competitors)
        
        Args:
            job_id: Database ID of job
            
        Returns:
            True if deleted, False if not found
        """
        job = self.get_by_id(job_id)
        if not job:
            return False
        
        self.db.delete(job)
        self.db.commit()
        return True

# Convenience functions for one-off operations
def get_recent_jobs(limit: int = 10) -> List[ScrapingJob]:
    """Get recent jobs (convenience function)"""
    with JobRepository() as repo:
        return repo.get_recent_jobs(limit=limit)

def get_current_running_job() -> Optional[ScrapingJob]:
    """Get currently running job (convenience function)"""
    with JobRepository() as repo:
        return repo.get_current_running_job()

def create_job(job_data: Dict[str, Any], competitor_ids: List[int] = None) -> ScrapingJob:
    """Create new job (convenience function)"""
    with JobRepository() as repo:
        return repo.create_job(job_data, competitor_ids)

def update_job_status(job_id: int, status: str, message: str = None, 
                     progress: int = None, **kwargs) -> Optional[ScrapingJob]:
    """Update job status (convenience function)"""
    update_data = {'status': status}
    if message:
        update_data['message'] = message
    if progress is not None:
        update_data['progress'] = progress
    update_data.update(kwargs)
    
    with JobRepository() as repo:
        return repo.update_job(job_id, update_data)