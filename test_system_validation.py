#!/usr/bin/env python3
"""
Comprehensive system validation tests for Meta Ad Scraper database migration.

This test suite validates all major functionality after the database migration:
- Database connectivity and CRUD operations
- Job tracking lifecycle
- UI integration points
- Data persistence after server restart simulation
- Storage management and cleanup
- API endpoint functionality
"""

import os
import sys
import json
import time
import tempfile
import shutil
from datetime import datetime, timedelta
from pathlib import Path

# Add current directory to path
sys.path.append(os.getcwd())

# Test framework imports
import unittest
from unittest.mock import patch, MagicMock

# Application imports
from database.connection import init_database, get_db_session, test_connection
from database.models import Competitor, ScrapingJob, JobCompetitor
from repositories.competitor_repository import CompetitorRepository
from repositories.job_repository import JobRepository, create_job, get_recent_jobs
from storage_manager import StorageManager
from maintenance.cleanup import DataCleanupManager
from config import Config
from app import app


class TestDatabaseIntegration(unittest.TestCase):
    """Test database connectivity and basic operations"""
    
    def setUp(self):
        """Set up test database"""
        self.test_db_path = "test_meta_ads.db"
        os.environ["DATABASE_URL"] = f"sqlite:///{self.test_db_path}"
        init_database()
    
    def tearDown(self):
        """Clean up test database"""
        if os.path.exists(self.test_db_path):
            os.remove(self.test_db_path)
    
    def test_database_connection(self):
        """Test basic database connectivity"""
        self.assertTrue(test_connection())
    
    def test_database_initialization(self):
        """Test that all tables are created properly"""
        session = get_db_session()
        try:
            # Test that we can query each table
            competitors = session.query(Competitor).all()
            jobs = session.query(ScrapingJob).all()
            job_competitors = session.query(JobCompetitor).all()
            
            # Should not raise exceptions
            self.assertIsInstance(competitors, list)
            self.assertIsInstance(jobs, list)
            self.assertIsInstance(job_competitors, list)
            
        finally:
            session.close()


class TestCompetitorCRUD(unittest.TestCase):
    """Test competitor CRUD operations"""
    
    def setUp(self):
        """Set up test database"""
        self.test_db_path = "test_competitors.db"
        os.environ["DATABASE_URL"] = f"sqlite:///{self.test_db_path}"
        init_database()
    
    def tearDown(self):
        """Clean up test database"""
        if os.path.exists(self.test_db_path):
            os.remove(self.test_db_path)
    
    def test_create_competitor(self):
        """Test creating a new competitor"""
        with CompetitorRepository() as repo:
            competitor_data = {
                'name': 'Test Company',
                'page_id': 'test123',
                'facebook_url': 'https://facebook.com/test123',
                'category': 'Technology',
                'priority': 'high',
                'active': True
            }
            
            competitor = repo.create(competitor_data)
            
            self.assertIsNotNone(competitor.id)
            self.assertEqual(competitor.name, 'Test Company')
            self.assertEqual(competitor.page_id, 'test123')
            self.assertTrue(competitor.active)
    
    def test_get_competitor(self):
        """Test retrieving a competitor"""
        with CompetitorRepository() as repo:
            # Create competitor
            competitor_data = {
                'name': 'Test Company 2',
                'page_id': 'test456',
                'category': 'Retail'
            }
            created = repo.create(competitor_data)
            
            # Retrieve competitor
            retrieved = repo.get_by_id(created.id)
            
            self.assertIsNotNone(retrieved)
            self.assertEqual(retrieved.name, 'Test Company 2')
            self.assertEqual(retrieved.page_id, 'test456')
    
    def test_update_competitor(self):
        """Test updating a competitor"""
        with CompetitorRepository() as repo:
            # Create competitor
            competitor = repo.create({
                'name': 'Original Name',
                'page_id': 'update_test',
                'active': True
            })
            
            # Update competitor
            updated = repo.update_by_page_id('update_test', {
                'name': 'Updated Name',
                'active': False
            })
            
            self.assertIsNotNone(updated)
            self.assertEqual(updated.name, 'Updated Name')
            self.assertFalse(updated.active)
    
    def test_delete_competitor(self):
        """Test deleting a competitor"""
        with CompetitorRepository() as repo:
            # Create competitor
            competitor = repo.create({
                'name': 'To Delete',
                'page_id': 'delete_test'
            })
            
            # Delete competitor
            deleted = repo.delete_by_page_id('delete_test')
            self.assertTrue(deleted)
            
            # Verify deletion
            retrieved = repo.get_by_page_id('delete_test')
            self.assertIsNone(retrieved)


class TestJobTracking(unittest.TestCase):
    """Test job tracking functionality"""
    
    def setUp(self):
        """Set up test database and competitors"""
        self.test_db_path = "test_jobs.db"
        os.environ["DATABASE_URL"] = f"sqlite:///{self.test_db_path}"
        init_database()
        
        # Create test competitors
        with CompetitorRepository() as repo:
            self.competitor1 = repo.create({
                'name': 'Test Competitor 1',
                'page_id': 'comp1',
                'active': True
            })
            self.competitor2 = repo.create({
                'name': 'Test Competitor 2', 
                'page_id': 'comp2',
                'active': True
            })
    
    def tearDown(self):
        """Clean up test database"""
        if os.path.exists(self.test_db_path):
            os.remove(self.test_db_path)
    
    def test_create_job(self):
        """Test creating a scraping job"""
        job_data = {
            'status': 'running',
            'start_time': datetime.utcnow(),
            'message': 'Test job',
            'config_json': {'test': True},
            'created_by': 'test_user'
        }
        
        job = create_job(job_data, [self.competitor1.id, self.competitor2.id])
        
        self.assertIsNotNone(job.id)
        self.assertEqual(job.status, 'running')
        self.assertEqual(len(job.job_competitors), 2)
    
    def test_job_lifecycle(self):
        """Test complete job lifecycle"""
        from repositories.job_repository import update_job_status
        
        # Create job
        job = create_job({
            'status': 'running',
            'start_time': datetime.utcnow(),
            'message': 'Starting test job'
        }, [self.competitor1.id])
        
        # Update progress
        update_job_status(job.id, 'running', 'Processing data...', 50)
        
        # Complete job
        update_job_status(
            job.id, 
            'completed', 
            'Job completed successfully',
            100,
            total_ads=25,
            raw_data_file='test_raw.json'
        )
        
        # Verify final state
        with JobRepository() as repo:
            completed_job = repo.get_by_id(job.id)
            self.assertEqual(completed_job.status, 'completed')
            self.assertEqual(completed_job.progress, 100)
            self.assertEqual(completed_job.total_ads, 25)
            self.assertIsNotNone(completed_job.end_time)
    
    def test_recent_jobs_retrieval(self):
        """Test retrieving recent jobs"""
        # Create multiple jobs with different timestamps
        now = datetime.utcnow()
        
        jobs = []
        for i in range(3):
            job_time = now - timedelta(hours=i)
            job = create_job({
                'status': 'completed',
                'start_time': job_time,
                'message': f'Test job {i}'
            }, [self.competitor1.id])
            # Update with end_time after creation
            with JobRepository() as repo:
                repo.update_job(job.id, {'end_time': job_time + timedelta(minutes=30)})
            jobs.append(job)
        
        # Retrieve recent jobs
        recent = get_recent_jobs(limit=5)
        
        self.assertGreaterEqual(len(recent), 3)
        # Should be ordered by most recent first
        self.assertTrue(recent[0].start_time >= recent[1].start_time)


class TestFlaskAPIEndpoints(unittest.TestCase):
    """Test Flask API endpoints"""
    
    def setUp(self):
        """Set up test Flask app and database"""
        self.test_db_path = "test_api.db"
        os.environ["DATABASE_URL"] = f"sqlite:///{self.test_db_path}"
        init_database()
        
        app.config['TESTING'] = True
        self.client = app.test_client()
    
    def tearDown(self):
        """Clean up test database"""
        if os.path.exists(self.test_db_path):
            os.remove(self.test_db_path)
    
    def test_competitors_api(self):
        """Test competitors API endpoints"""
        # Test GET /api/competitors
        response = self.client.get('/api/competitors')
        self.assertEqual(response.status_code, 200)
        competitors = response.get_json()
        self.assertIsInstance(competitors, list)
        
        # Test POST /api/competitors
        new_competitor = {
            'name': 'API Test Company',
            'page_id': 'api_test_123',
            'category': 'Technology'
        }
        
        response = self.client.post('/api/competitors', 
                                  json=new_competitor,
                                  content_type='application/json')
        self.assertEqual(response.status_code, 200)
        result = response.get_json()
        self.assertTrue(result['success'])
        
        # Test GET after creation
        response = self.client.get('/api/competitors')
        competitors = response.get_json()
        self.assertGreater(len(competitors), 0)
        
        # Find our created competitor
        created_comp = next((c for c in competitors if c['page_id'] == 'api_test_123'), None)
        self.assertIsNotNone(created_comp)
        self.assertEqual(created_comp['name'], 'API Test Company')
    
    def test_jobs_api(self):
        """Test job-related API endpoints"""
        # Test /api/jobs/recent
        response = self.client.get('/api/jobs/recent')
        self.assertEqual(response.status_code, 200)
        jobs = response.get_json()
        self.assertIsInstance(jobs, list)
        
        # Test /api/jobs/statistics  
        response = self.client.get('/api/jobs/statistics')
        self.assertEqual(response.status_code, 200)
        stats = response.get_json()
        self.assertIn('total_jobs', stats)
    
    def test_storage_api(self):
        """Test storage management API endpoints"""
        # Test /api/storage/statistics
        response = self.client.get('/api/storage/statistics')
        self.assertEqual(response.status_code, 200)
        stats = response.get_json()
        self.assertIn('files', stats)
        self.assertIn('size', stats)
    
    def test_maintenance_api(self):
        """Test maintenance API endpoints"""
        # Test /api/maintenance/recommendations
        response = self.client.get('/api/maintenance/recommendations')
        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertTrue(data['success'])
        self.assertIn('recommendations', data)


class TestDataPersistence(unittest.TestCase):
    """Test data persistence across app restarts"""
    
    def setUp(self):
        """Set up persistent test database"""
        self.test_db_path = "test_persistence.db"
        os.environ["DATABASE_URL"] = f"sqlite:///{self.test_db_path}"
    
    def tearDown(self):
        """Clean up test database"""
        if os.path.exists(self.test_db_path):
            os.remove(self.test_db_path)
    
    def test_competitor_persistence(self):
        """Test that competitors persist across database connections"""
        # Initialize database and create competitor
        init_database()
        
        with CompetitorRepository() as repo:
            competitor = repo.create({
                'name': 'Persistent Test Company',
                'page_id': 'persist_123',
                'category': 'Test'
            })
            competitor_id = competitor.id
        
        # Simulate app restart by creating new connection
        # (In real scenario, this would be a new process)
        init_database()  # Safe to call multiple times
        
        with CompetitorRepository() as repo:
            retrieved = repo.get_by_id(competitor_id)
            self.assertIsNotNone(retrieved)
            self.assertEqual(retrieved.name, 'Persistent Test Company')
            self.assertEqual(retrieved.page_id, 'persist_123')
    
    def test_job_persistence(self):
        """Test that job records persist across database connections"""
        # Initialize and create job
        init_database()
        
        with CompetitorRepository() as comp_repo:
            competitor = comp_repo.create({
                'name': 'Job Test Company',
                'page_id': 'job_persist'
            })
        
        job = create_job({
            'status': 'completed',
            'start_time': datetime.utcnow(),
            'message': 'Persistence test job'
        }, [competitor.id])
        
        # Update job with total_ads after creation
        with JobRepository() as repo:
            repo.update_job(job.id, {'total_ads': 42})
        
        job_id = job.id
        
        # Simulate restart
        init_database()
        
        with JobRepository() as repo:
            retrieved_job = repo.get_by_id(job_id)
            self.assertIsNotNone(retrieved_job)
            self.assertEqual(retrieved_job.status, 'completed')
            self.assertEqual(retrieved_job.total_ads, 42)


class TestStorageManager(unittest.TestCase):
    """Test storage management functionality"""
    
    def setUp(self):
        """Set up test environment"""
        self.test_data_dir = Path("test_data")
        self.test_data_dir.mkdir(exist_ok=True)
        self.storage_manager = StorageManager()
    
    def tearDown(self):
        """Clean up test data"""
        if self.test_data_dir.exists():
            shutil.rmtree(self.test_data_dir)
    
    def test_storage_statistics(self):
        """Test storage statistics calculation"""
        # Create test files
        test_file = self.test_data_dir / "test_file.json"
        test_file.write_text('{"test": "data"}')
        
        stats = self.storage_manager.get_storage_statistics()
        
        self.assertIn('files', stats)
        self.assertIn('size', stats)
        self.assertIn('health', stats)
    
    def test_file_cleanup_dry_run(self):
        """Test file cleanup in dry-run mode"""
        # Create old test file
        old_file = self.test_data_dir / "old_file.json"
        old_file.write_text('{"old": "data"}')
        
        # Make it appear old by modifying timestamp
        old_timestamp = time.time() - (40 * 24 * 60 * 60)  # 40 days ago
        os.utime(old_file, (old_timestamp, old_timestamp))
        
        result = self.storage_manager.cleanup_old_files(
            retention_days=30, 
            archive_old=True
        )
        
        self.assertIn('files_archived', result)
        # File should still exist after dry run
        self.assertTrue(old_file.exists())


class TestCleanupUtilities(unittest.TestCase):
    """Test maintenance and cleanup utilities"""
    
    def setUp(self):
        """Set up test database"""
        self.test_db_path = "test_cleanup.db"
        os.environ["DATABASE_URL"] = f"sqlite:///{self.test_db_path}"
        init_database()
        self.cleanup_manager = DataCleanupManager()
    
    def tearDown(self):
        """Clean up test database"""
        if os.path.exists(self.test_db_path):
            os.remove(self.test_db_path)
    
    def test_recommendations(self):
        """Test cleanup recommendations"""
        recommendations = self.cleanup_manager.get_cleanup_recommendations()
        
        self.assertIn('actions', recommendations)
        self.assertIn('potential_savings_mb', recommendations)
        self.assertIn('storage_stats', recommendations)
    
    def test_database_vacuum(self):
        """Test database vacuum operation"""
        result = self.cleanup_manager.vacuum_database()
        
        self.assertTrue(result['success'])
        self.assertIn('operations', result)
        self.assertGreater(len(result['operations']), 0)
    
    def test_orphaned_files_detection(self):
        """Test detection of orphaned files"""
        # This is a dry run test
        result = self.cleanup_manager.cleanup_orphaned_files(dry_run=True)
        
        self.assertIn('files_deleted', result)
        self.assertIn('space_freed_mb', result)


class TestConfigIntegration(unittest.TestCase):
    """Test integration with existing config system"""
    
    def test_config_competitor_fallback(self):
        """Test that Config still works as fallback"""
        competitors = Config.get_active_competitors()
        self.assertIsInstance(competitors, list)
        
        # Should return competitors from config or database
        for competitor in competitors:
            self.assertTrue(hasattr(competitor, 'name'))
            self.assertTrue(hasattr(competitor, 'page_id'))


def run_comprehensive_tests():
    """Run all test suites and provide summary"""
    print("🧪 Running Comprehensive System Validation Tests")
    print("=" * 60)
    
    # Test suites to run
    test_suites = [
        TestDatabaseIntegration,
        TestCompetitorCRUD,
        TestJobTracking,
        TestFlaskAPIEndpoints,
        TestDataPersistence,
        TestStorageManager,
        TestCleanupUtilities,
        TestConfigIntegration
    ]
    
    total_tests = 0
    total_failures = 0
    total_errors = 0
    
    for test_suite in test_suites:
        print(f"\n📋 Running {test_suite.__name__}...")
        
        suite = unittest.TestLoader().loadTestsFromTestCase(test_suite)
        runner = unittest.TextTestRunner(verbosity=1, stream=open(os.devnull, 'w'))
        result = runner.run(suite)
        
        tests_run = result.testsRun
        failures = len(result.failures)
        errors = len(result.errors)
        
        total_tests += tests_run
        total_failures += failures
        total_errors += errors
        
        if failures == 0 and errors == 0:
            print(f"   ✅ All {tests_run} tests passed")
        else:
            print(f"   ❌ {failures} failures, {errors} errors out of {tests_run} tests")
            
            # Print failure/error details
            for test, traceback in result.failures + result.errors:
                print(f"      • {test}: {traceback.split('AssertionError:')[-1].strip() if 'AssertionError:' in traceback else 'Error'}")
    
    print("\n" + "=" * 60)
    print("📊 VALIDATION SUMMARY")
    print(f"Total Tests: {total_tests}")
    print(f"Passed: {total_tests - total_failures - total_errors}")
    print(f"Failed: {total_failures}")
    print(f"Errors: {total_errors}")
    
    if total_failures == 0 and total_errors == 0:
        print("🎉 ALL TESTS PASSED - System validation successful!")
        return True
    else:
        print("⚠️  Some tests failed - please review and fix issues")
        return False


if __name__ == '__main__':
    success = run_comprehensive_tests()
    sys.exit(0 if success else 1)