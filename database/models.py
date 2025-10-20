"""
SQLAlchemy models for Meta Ad Scraper database

Models:
- Competitor: Stores competitor information (replaces config.py hardcoding)
- ScrapingJob: Tracks scraping job history and metadata
- JobCompetitor: Many-to-many relationship between jobs and competitors

Design principles:
- PostgreSQL-compatible (uses SQLAlchemy abstractions)
- Includes created_at/updated_at timestamps
- Foreign key relationships with proper cascading
- JSON fields for flexible configuration storage
"""

from sqlalchemy import Column, Integer, String, Boolean, Text, DateTime, ForeignKey, JSON, Index
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from datetime import datetime
from database.connection import Base

class Competitor(Base):
    """
    Competitor model - stores persistent competitor data
    
    Replaces the hardcoded competitors in config.py with database persistence.
    Competitors added via the UI will now survive server restarts.
    """
    __tablename__ = "competitors"
    
    # Primary key
    id = Column(Integer, primary_key=True, index=True)
    
    # Competitor identification
    page_id = Column(String(255), unique=True, nullable=False, index=True)
    name = Column(String(255), nullable=False)
    facebook_url = Column(Text)
    
    # Classification
    category = Column(String(100), default="Unknown")
    priority = Column(String(20), default="medium")  # high, medium, low
    active = Column(Boolean, default=True, index=True)
    
    # Audit timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    
    # Relationships
    job_competitors = relationship("JobCompetitor", back_populates="competitor", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Competitor(id={self.id}, name='{self.name}', page_id='{self.page_id}')>"
    
    def to_dict(self):
        """Convert model to dictionary for API responses"""
        return {
            "id": self.id,
            "page_id": self.page_id,
            "name": self.name,
            "facebook_url": self.facebook_url,
            "category": self.category,
            "priority": self.priority,
            "active": self.active,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None
        }
    
    def to_config_competitor(self):
        """Convert to config.py Competitor dataclass format for backward compatibility"""
        from config import Competitor as ConfigCompetitor
        return ConfigCompetitor(
            name=self.name,
            page_id=self.page_id,
            facebook_url=self.facebook_url,
            category=self.category,
            priority=self.priority,
            active=self.active
        )

class ScrapingJob(Base):
    """
    Scraping job model - tracks job history and metadata
    
    Replaces the in-memory scraping_status dictionary with persistent job tracking.
    Enables "Recent Jobs" UI functionality and job history analysis.
    """
    __tablename__ = "scraping_jobs"
    
    # Primary key
    id = Column(Integer, primary_key=True, index=True)
    
    # Job status and timing
    status = Column(String(50), nullable=False, index=True)  # running, completed, failed, cancelled
    start_time = Column(DateTime(timezone=True), nullable=False, index=True)
    end_time = Column(DateTime(timezone=True))
    
    # Progress tracking
    progress = Column(Integer, default=0)  # 0-100 percentage
    message = Column(Text)  # Current status message
    
    # Results and metrics
    total_ads = Column(Integer, default=0)
    competitors_count = Column(Integer, default=0)
    
    # Configuration and error handling
    config_json = Column(JSON)  # Store scraping parameters as JSON
    error_message = Column(Text)
    
    # File references
    raw_data_file = Column(String(255))  # Path to raw JSON file
    processed_data_file = Column(String(255))  # Path to processed data file
    
    # User tracking (for future multi-user support)
    created_by = Column(String(100), default="system")
    
    # Audit timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    job_competitors = relationship("JobCompetitor", back_populates="job", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<ScrapingJob(id={self.id}, status='{self.status}', competitors={self.competitors_count})>"
    
    @property
    def duration_minutes(self):
        """Calculate job duration in minutes"""
        if self.start_time and self.end_time:
            delta = self.end_time - self.start_time
            return round(delta.total_seconds() / 60, 1)
        return None
    
    @property
    def is_running(self):
        """Check if job is currently running"""
        return self.status == 'running'
    
    @property
    def is_completed(self):
        """Check if job completed successfully"""
        return self.status == 'completed'
    
    @property
    def has_error(self):
        """Check if job failed with error"""
        return self.status == 'failed'
    
    def to_dict(self, include_competitors=True):
        """Convert model to dictionary for API responses"""
        data = {
            "id": self.id,
            "status": self.status,
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "progress": self.progress,
            "message": self.message,
            "total_ads": self.total_ads,
            "competitors_count": self.competitors_count,
            "config_json": self.config_json,
            "error_message": self.error_message,
            "raw_data_file": self.raw_data_file,
            "processed_data_file": self.processed_data_file,
            "created_by": self.created_by,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "duration_minutes": self.duration_minutes,
            "is_running": self.is_running,
            "is_completed": self.is_completed,
            "has_error": self.has_error
        }
        
        if include_competitors:
            data["competitors"] = [jc.to_dict() for jc in self.job_competitors]
        
        return data

class JobCompetitor(Base):
    """
    Junction table for many-to-many relationship between jobs and competitors
    
    Tracks which competitors were included in each scraping job and their individual results.
    """
    __tablename__ = "job_competitors"
    
    # Primary key
    id = Column(Integer, primary_key=True, index=True)
    
    # Foreign keys
    job_id = Column(Integer, ForeignKey("scraping_jobs.id", ondelete="CASCADE"), nullable=False)
    competitor_id = Column(Integer, ForeignKey("competitors.id", ondelete="CASCADE"), nullable=False)
    
    # Per-competitor metrics
    ads_scraped = Column(Integer, default=0)
    status = Column(String(50), default="pending")  # pending, scraping, completed, failed
    error_message = Column(Text)
    
    # Audit timestamp
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationships
    job = relationship("ScrapingJob", back_populates="job_competitors")
    competitor = relationship("Competitor", back_populates="job_competitors")
    
    # Composite unique constraint
    __table_args__ = (
        Index('idx_job_competitor_unique', 'job_id', 'competitor_id', unique=True),
    )
    
    def __repr__(self):
        comp_name = self.competitor.name if self.competitor else f"competitor_{self.competitor_id}"
        return f"<JobCompetitor(job_id={self.job_id}, competitor='{comp_name}', ads={self.ads_scraped})>"
    
    def to_dict(self):
        """Convert model to dictionary for API responses"""
        return {
            "id": self.id,
            "job_id": self.job_id,
            "competitor_id": self.competitor_id,
            "competitor_name": self.competitor.name if self.competitor else None,
            "competitor_page_id": self.competitor.page_id if self.competitor else None,
            "ads_scraped": self.ads_scraped,
            "status": self.status,
            "error_message": self.error_message,
            "created_at": self.created_at.isoformat() if self.created_at else None
        }

# Optional: Ad metadata model for structured ad storage
# Uncomment if you want to store individual ad records in database
# 
# class AdMetadata(Base):
#     """
#     Optional model for storing individual ad metadata in database
#     
#     Note: This is optional - we're keeping raw ad data in JSON files
#     This would only store lightweight metadata for querying
#     """
#     __tablename__ = "ad_metadata"
#     
#     id = Column(Integer, primary_key=True, index=True)
#     job_id = Column(Integer, ForeignKey("scraping_jobs.id", ondelete="CASCADE"), nullable=False)
#     competitor_id = Column(Integer, ForeignKey("competitors.id", ondelete="CASCADE"))
#     
#     # Ad identification
#     ad_archive_id = Column(String(255), index=True)
#     ad_library_url = Column(Text)
#     
#     # Basic metadata
#     is_active = Column(Boolean)
#     start_date = Column(DateTime)
#     end_date = Column(DateTime)
#     cta_type = Column(String(100))
#     display_format = Column(String(100))
#     
#     # Audit
#     scraped_at = Column(DateTime(timezone=True), server_default=func.now())
#     
#     # Composite unique constraint
#     __table_args__ = (
#         Index('idx_job_ad_unique', 'job_id', 'ad_archive_id', unique=True),
#     )