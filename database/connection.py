"""
Database connection and session management for Meta Ad Scraper

Provides:
- SQLAlchemy engine configuration
- Session factory and dependency injection
- Database initialization utilities
- Support for both SQLite (dev) and PostgreSQL (prod)
"""

import os
import logging
from sqlalchemy import create_engine, event
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy import text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.engine import Engine
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig()
logging.getLogger('sqlalchemy.engine').setLevel(logging.WARNING)

# Database configuration
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///data/meta_ads.db")

# Create engine with appropriate settings
if "sqlite" in DATABASE_URL:
    # SQLite-specific configuration
    engine = create_engine(
        DATABASE_URL,
        connect_args={"check_same_thread": False},
        echo=False  # Set to True for SQL debugging
    )
    
    # Enable foreign key constraints for SQLite
    @event.listens_for(Engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        if 'sqlite' in str(dbapi_connection):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
else:
    # PostgreSQL configuration
    engine = create_engine(
        DATABASE_URL,
        pool_size=10,
        max_overflow=20,
        echo=False
    )

# Session factory
SessionLocal = sessionmaker(
    autocommit=False, 
    autoflush=False, 
    bind=engine
)

# Base class for all models
Base = declarative_base()

def get_db():
    """
    Dependency injection for database sessions
    
    Usage:
        db = next(get_db())
        try:
            # Use db session
        finally:
            db.close()
    """
    db = SessionLocal()
    try:
        yield db
    except Exception as e:
        db.rollback()
        raise e
    finally:
        db.close()

def get_db_session():
    """
    Direct database session getter
    
    Returns:
        SQLAlchemy session
    """
    return SessionLocal()

def init_database():
    """
    Initialize database by creating all tables
    
    This is safe to call multiple times - it won't recreate existing tables
    """
    try:
        # Ensure data directory exists for SQLite
        if "sqlite" in DATABASE_URL:
            os.makedirs("data", exist_ok=True)
        
        # Import all models to ensure they're registered
        from database.models import Competitor, ScrapingJob, JobCompetitor
        
        # Create all tables
        Base.metadata.create_all(bind=engine)
        
        print("✅ Database initialized successfully")
        return True
        
    except Exception as e:
        print(f"❌ Database initialization failed: {e}")
        return False

def test_connection():
    """
    Test database connection
    
    Returns:
        bool: True if connection successful, False otherwise
    """
    try:
        db = get_db_session()
        db.execute(text("SELECT 1"))
        db.close()
        print("✅ Database connection successful")
        return True
    except Exception as e:
        print(f"❌ Database connection failed: {e}")
        return False

# Health check function
def get_database_info():
    """
    Get database connection information
    
    Returns:
        dict: Database connection details
    """
    return {
        "database_url": DATABASE_URL.split('@')[0] + '@****' if '@' in DATABASE_URL else DATABASE_URL,
        "engine_info": str(engine.url),
        "is_sqlite": "sqlite" in DATABASE_URL,
        "is_postgresql": "postgresql" in DATABASE_URL
    }