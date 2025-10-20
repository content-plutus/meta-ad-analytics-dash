"""
Flask Web Application for Meta Ad Library Competitive Intelligence System
Provides web interface for competitor management, scraping, and dashboard visualization
"""
import os
import json
from datetime import datetime
from flask import Flask, render_template, request, jsonify, redirect, url_for, flash
from werkzeug.utils import secure_filename
import threading
import time

from config import Config, Competitor
from database.connection import init_database, get_database_info
from repositories.competitor_repository import CompetitorRepository
from repositories.job_repository import JobRepository, get_recent_jobs, get_current_running_job
from storage_manager import storage_manager, get_storage_stats, cleanup_files
from sqlalchemy.exc import IntegrityError

# Lazy imports for heavy modules to avoid startup dependency issues
EnhancedMetaAdScraper = None

def _lazy_imports():
    global EnhancedMetaAdScraper
    if EnhancedMetaAdScraper is None:
        from enhanced_scraper import EnhancedMetaAdScraper as _Scraper
        EnhancedMetaAdScraper = _Scraper

app = Flask(__name__)
app.secret_key = 'your-secret-key-change-this-in-production'

def initialize_database():
    """Initialize database when app starts"""
    try:
        if init_database():
            print("✅ Database initialized successfully")
            db_info = get_database_info()
            print(f"📊 Database: {db_info['database_url']}")
        else:
            print("⚠️  Database initialization failed - using fallback mode")
    except Exception as e:
        print(f"❌ Database error: {e} - using fallback mode")

# Initialize database immediately
initialize_database()

# Global variables for background tasks
scraping_status = {
    'is_running': False,
    'progress': 0,
    'message': '',
    'start_time': None,
    'results': None
}

@app.route('/')
def index():
    """Main dashboard page"""
    return render_template('dashboard.html')

@app.route('/competitors')
def competitors():
    """Competitor management page"""
    active_competitors = Config.get_active_competitors()
    return render_template('competitors.html', competitors=active_competitors)

@app.route('/scraping')
def scraping():
    """Scraping configuration and execution page"""
    competitors = Config.get_active_competitors()
    return render_template('scraping.html', competitors=competitors)

@app.route('/api/competitors', methods=['GET'])
def api_get_competitors():
    """API endpoint to get all competitors from database"""
    try:
        with CompetitorRepository() as repo:
            competitors = repo.get_all()
            return jsonify([comp.to_dict() for comp in competitors])
    except Exception as e:
        print(f"Database error in api_get_competitors: {e}")
        # Fallback to config-based competitors
        competitors = [comp.to_dict() for comp in Config.COMPETITORS]
        return jsonify(competitors)

@app.route('/api/competitors', methods=['POST'])
def api_add_competitor():
    """API endpoint to add a new competitor to database"""
    data = request.get_json()
    
    try:
        with CompetitorRepository() as repo:
            competitor = repo.create({
                'name': data['name'],
                'page_id': data['page_id'],
                'facebook_url': data.get('facebook_url'),
                'category': data.get('category', 'Unknown'),
                'priority': data.get('priority', 'medium'),
                'active': data.get('active', True)
            })
            
            return jsonify({
                'success': True,
                'message': 'Competitor added successfully',
                'competitor': competitor.to_dict()
            })
            
    except IntegrityError:
        return jsonify({
            'success': False,
            'message': f'Competitor with page_id "{data.get("page_id")}" already exists'
        }), 400
    except ValueError as e:
        return jsonify({
            'success': False,
            'message': str(e)
        }), 400
    except Exception as e:
        print(f"Database error in api_add_competitor: {e}")
        return jsonify({
            'success': False,
            'message': f'Error adding competitor: {str(e)}'
        }), 500

@app.route('/api/competitors/<page_id>', methods=['PUT'])
def api_update_competitor(page_id):
    """API endpoint to update a competitor in database"""
    data = request.get_json()
    
    try:
        with CompetitorRepository() as repo:
            competitor = repo.update_by_page_id(page_id, {
                'name': data.get('name'),
                'facebook_url': data.get('facebook_url'),
                'category': data.get('category'),
                'priority': data.get('priority'),
                'active': data.get('active')
            })
            
            if competitor:
                return jsonify({
                    'success': True,
                    'message': 'Competitor updated successfully',
                    'competitor': competitor.to_dict()
                })
            else:
                return jsonify({
                    'success': False,
                    'message': 'Competitor not found'
                }), 404
                
    except Exception as e:
        print(f"Database error in api_update_competitor: {e}")
        return jsonify({
            'success': False,
            'message': f'Error updating competitor: {str(e)}'
        }), 500

@app.route('/api/competitors/<page_id>', methods=['DELETE'])
def api_delete_competitor(page_id):
    """API endpoint to delete a competitor from database"""
    try:
        with CompetitorRepository() as repo:
            deleted = repo.delete_by_page_id(page_id)
            
            if deleted:
                return jsonify({
                    'success': True,
                    'message': 'Competitor deleted successfully'
                })
            else:
                return jsonify({
                    'success': False,
                    'message': 'Competitor not found'
                }), 404
                
    except Exception as e:
        print(f"Database error in api_delete_competitor: {e}")
        return jsonify({
            'success': False,
            'message': f'Error deleting competitor: {str(e)}'
        }), 500

@app.route('/api/scrape', methods=['POST'])
def api_start_scraping():
    """API endpoint to start scraping process"""
    global scraping_status
    
    if scraping_status['is_running']:
        return jsonify({
            'success': False,
            'message': 'Scraping is already in progress'
        }), 400
    
    data = request.get_json()
    selected_competitors = data.get('competitors', [])
    custom_params = data.get('parameters', {})
    
    # Start scraping in background thread
    thread = threading.Thread(
        target=run_scraping_background,
        args=(selected_competitors, custom_params)
    )
    thread.daemon = True
    thread.start()
    
    return jsonify({
        'success': True,
        'message': 'Scraping started successfully'
    })

@app.route('/api/scrape/status', methods=['GET'])
def api_scraping_status():
    """API endpoint to get scraping status from database"""
    try:
        # Check for running job in database
        running_job = get_current_running_job()
        
        if running_job:
            # Return database status for running job
            status = {
                'is_running': True,
                'job_id': running_job.id,
                'progress': running_job.progress,
                'message': running_job.message,
                'start_time': running_job.start_time.isoformat(),
                'results': None
            }
            
            # Calculate elapsed time
            if running_job.start_time:
                elapsed = datetime.now() - running_job.start_time.replace(tzinfo=None)
                status['elapsed_seconds'] = int(elapsed.total_seconds())
            
            return jsonify(status)
        else:
            # Check in-memory status for recently completed jobs
            if scraping_status.get('results'):
                return jsonify(scraping_status)
            else:
                # Return default ready status
                return jsonify({
                    'is_running': False,
                    'progress': 0,
                    'message': 'Ready',
                    'start_time': None,
                    'results': None
                })
                
    except Exception as e:
        print(f"Database error in api_scraping_status: {e}")
        # Fallback to in-memory status
        return jsonify(scraping_status)

@app.route('/api/dashboard-data', methods=['GET'])
def api_get_dashboard_data():
    """API endpoint to get dashboard data"""
    try:
        dashboard_file = os.path.join(Config.OUTPUT_DIR, Config.DASHBOARD_DATA_FILE)
        
        if os.path.exists(dashboard_file):
            with open(dashboard_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            return jsonify(data)
        else:
            # Return empty data structure if no data exists
            return jsonify({
                'summary': {},
                'competitors': {},
                'charts': {},
                'ads': [],
                'last_updated': None
            })
            
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Error loading dashboard data: {str(e)}'
        }), 500

@app.route('/api/analytics', methods=['GET'])
def api_get_analytics():
    """API endpoint to get detailed analytics"""
    try:
        processed_file = os.path.join(Config.OUTPUT_DIR, Config.PROCESSED_DATA_FILE)
        
        if os.path.exists(processed_file):
            with open(processed_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            return jsonify(data.get('analytics', {}))
        else:
            return jsonify({})
            
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Error loading analytics: {str(e)}'
        }), 500

@app.route('/api/jobs/recent', methods=['GET'])
def api_get_recent_jobs():
    """API endpoint to get recent scraping jobs"""
    try:
        limit = request.args.get('limit', 10, type=int)
        
        with JobRepository() as repo:
            jobs = repo.get_recent_jobs(limit=limit)
            return jsonify([job.to_dict() for job in jobs])
            
    except Exception as e:
        print(f"Database error in api_get_recent_jobs: {e}")
        return jsonify({
            'success': False,
            'message': f'Error loading recent jobs: {str(e)}'
        }), 500

@app.route('/api/jobs/<int:job_id>', methods=['GET'])
def api_get_job(job_id):
    """API endpoint to get specific job details"""
    try:
        with JobRepository() as repo:
            job = repo.get_by_id(job_id)
            if job:
                return jsonify(job.to_dict())
            else:
                return jsonify({
                    'success': False,
                    'message': 'Job not found'
                }), 404
                
    except Exception as e:
        print(f"Database error in api_get_job: {e}")
        return jsonify({
            'success': False,
            'message': f'Error loading job: {str(e)}'
        }), 500

@app.route('/api/jobs/statistics', methods=['GET'])
def api_get_job_statistics():
    """API endpoint to get job statistics"""
    try:
        with JobRepository() as repo:
            stats = repo.get_jobs_statistics()
            return jsonify(stats)
            
    except Exception as e:
        print(f"Database error in api_get_job_statistics: {e}")
        return jsonify({
            'success': False,
            'message': f'Error loading job statistics: {str(e)}'
        }), 500

@app.route('/api/storage/statistics', methods=['GET'])
def api_get_storage_statistics():
    """API endpoint to get storage statistics"""
    try:
        stats = get_storage_stats()
        return jsonify(stats)
        
    except Exception as e:
        print(f"Error in api_get_storage_statistics: {e}")
        return jsonify({
            'success': False,
            'message': f'Error loading storage statistics: {str(e)}'
        }), 500

@app.route('/api/storage/cleanup', methods=['POST'])
def api_cleanup_storage():
    """API endpoint to cleanup old files"""
    try:
        data = request.get_json() or {}
        retention_days = data.get('retention_days', 60)
        archive_old = data.get('archive_old', True)
        
        # Validate parameters
        if not isinstance(retention_days, int) or retention_days < 1:
            return jsonify({
                'success': False,
                'message': 'retention_days must be a positive integer'
            }), 400
        
        cleanup_stats = cleanup_files(retention_days, archive_old)
        
        return jsonify({
            'success': True,
            'message': f'Cleanup completed successfully',
            'statistics': cleanup_stats
        })
        
    except Exception as e:
        print(f"Error in api_cleanup_storage: {e}")
        return jsonify({
            'success': False,
            'message': f'Error during cleanup: {str(e)}'
        }), 500

@app.route('/api/storage/backup', methods=['POST'])
def api_backup_database():
    """API endpoint to create database backup"""
    try:
        data = request.get_json() or {}
        backup_name = data.get('backup_name')
        
        backup_path = storage_manager.backup_database(backup_name)
        
        return jsonify({
            'success': True,
            'message': 'Database backup created successfully',
            'backup_path': backup_path
        })
        
    except Exception as e:
        print(f"Error in api_backup_database: {e}")
        return jsonify({
            'success': False,
            'message': f'Error creating backup: {str(e)}'
        }), 500

@app.route('/api/maintenance/cleanup', methods=['POST'])
def api_maintenance_cleanup():
    """API endpoint for data cleanup operations"""
    try:
        from maintenance.cleanup import DataCleanupManager
        
        data = request.get_json() or {}
        cleanup_type = data.get('type', 'jobs')  # jobs, files, vacuum, archive, full
        retention_days = data.get('retention_days', 60)
        dry_run = data.get('dry_run', False)
        
        cleanup_manager = DataCleanupManager()
        
        if cleanup_type == 'jobs':
            stats = cleanup_manager.cleanup_old_jobs(retention_days, dry_run)
            return jsonify({
                'success': True,
                'type': 'jobs',
                'statistics': stats
            })
            
        elif cleanup_type == 'files':
            stats = cleanup_manager.cleanup_orphaned_files(dry_run)
            return jsonify({
                'success': True,
                'type': 'files',
                'statistics': stats
            })
            
        elif cleanup_type == 'vacuum':
            stats = cleanup_manager.vacuum_database()
            return jsonify({
                'success': stats['success'],
                'type': 'vacuum',
                'statistics': stats
            })
            
        elif cleanup_type == 'archive':
            stats = cleanup_manager.archive_old_files(retention_days, dry_run)
            return jsonify({
                'success': True,
                'type': 'archive',
                'statistics': stats
            })
            
        elif cleanup_type == 'full':
            # Run comprehensive cleanup
            job_stats = cleanup_manager.cleanup_old_jobs(retention_days, dry_run)
            file_stats = cleanup_manager.cleanup_orphaned_files(dry_run)
            
            results = {
                'jobs': job_stats,
                'files': file_stats
            }
            
            if not dry_run:
                vacuum_stats = cleanup_manager.vacuum_database()
                results['vacuum'] = vacuum_stats
            
            total_freed = job_stats.get('space_freed_mb', 0) + file_stats.get('space_freed_mb', 0)
            
            return jsonify({
                'success': True,
                'type': 'full',
                'statistics': results,
                'total_space_freed_mb': total_freed
            })
            
        else:
            return jsonify({
                'success': False,
                'message': f'Unknown cleanup type: {cleanup_type}'
            }), 400
            
    except Exception as e:
        print(f"Error in api_maintenance_cleanup: {e}")
        return jsonify({
            'success': False,
            'message': f'Error during cleanup: {str(e)}'
        }), 500

@app.route('/api/maintenance/recommendations', methods=['GET'])
def api_maintenance_recommendations():
    """API endpoint to get cleanup recommendations"""
    try:
        from maintenance.cleanup import DataCleanupManager
        
        cleanup_manager = DataCleanupManager()
        recommendations = cleanup_manager.get_cleanup_recommendations()
        
        return jsonify({
            'success': True,
            'recommendations': recommendations
        })
        
    except Exception as e:
        print(f"Error in api_maintenance_recommendations: {e}")
        return jsonify({
            'success': False,
            'message': f'Error getting recommendations: {str(e)}'
        }), 500

def run_scraping_background(selected_competitors, custom_params):
    """Run scraping process in background thread with database job tracking"""
    global scraping_status
    job_id = None
    
    try:
        # Create job record in database
        from repositories.job_repository import JobRepository, create_job
        from repositories.competitor_repository import get_competitor_by_page_id
        
        # Get competitor IDs from page_ids
        competitor_ids = []
        competitor_objects = []
        for page_id in selected_competitors:
            comp = get_competitor_by_page_id(page_id)
            if comp:
                competitor_ids.append(comp.id)
                competitor_objects.append(comp.to_config_competitor())
        
        # Create job record
        job = create_job({
            'status': 'running',
            'start_time': datetime.utcnow(),
            'progress': 0,
            'message': 'Initializing scraper...',
            'config_json': {
                'selected_competitors': selected_competitors,
                'custom_params': custom_params
            },
            'created_by': 'web_interface'
        }, competitor_ids)
        
        job_id = job.id
        print(f"✅ Created job record with ID: {job_id}")
        
        # Update in-memory status for immediate UI feedback
        scraping_status.update({
            'is_running': True,
            'job_id': job_id,
            'progress': 0,
            'message': 'Initializing scraper...',
            'start_time': datetime.now().isoformat(),
            'results': None
        })
    
    # Continue with scraping process
        _lazy_imports()
        scraper = EnhancedMetaAdScraper()
        
        def update_job_progress(progress, message):
            """Helper function to update both database and in-memory status"""
            if job_id:
                from repositories.job_repository import update_job_status
                update_job_status(job_id, 'running', message, progress)
            scraping_status.update({
                'progress': progress,
                'message': message
            })
        
        # Test API connection
        update_job_progress(10, 'Testing API connection...')
        
        if not scraper.test_api_connection():
            raise Exception("Failed to connect to Apify API")
        
        # Prepare competitors list  
        update_job_progress(20, 'Preparing competitor list...')
        
        # Use the competitor objects we already retrieved
        competitors = competitor_objects if competitor_objects else Config.get_active_competitors()
        
        if not competitors:
            raise Exception("No competitors selected for scraping")
        
        # Start scraping
        update_job_progress(30, f'Scraping ads for {len(competitors)} competitors...')
        
        ads_data = scraper.scrape_competitors(competitors, custom_params)
        
        # Process data
        update_job_progress(70, 'Processing and analyzing data...')
        
        processed_data = scraper.process_and_analyze(ads_data)
        
        # Get filename for raw data file
        raw_filename = None
        if hasattr(scraper, 'last_raw_file'):
            raw_filename = scraper.last_raw_file
        else:
            # Try to find most recent raw file
            import glob
            raw_files = glob.glob(os.path.join(Config.OUTPUT_DIR, 'raw_ads_*.json'))
            if raw_files:
                raw_filename = os.path.basename(max(raw_files, key=os.path.getctime))
        
        # Complete job in database
        if job_id:
            from repositories.job_repository import update_job_status
            update_job_status(
                job_id, 
                'completed', 
                'Scraping completed successfully!', 
                100,
                total_ads=processed_data.get('total_ads', 0),
                raw_data_file=raw_filename,
                processed_data_file='processed_ads_data.json'
            )
        
        # Update in-memory status for UI
        scraping_status.update({
            'progress': 100,
            'message': 'Scraping completed successfully!',
            'results': {
                'total_ads': processed_data.get('total_ads', 0),
                'competitors_analyzed': len(processed_data.get('competitors', [])),
                'completion_time': datetime.now().isoformat()
            }
        })
        
        print(f"✅ Job {job_id} completed successfully")
        
        # Keep status for 5 minutes then reset
        time.sleep(300)
        
    except Exception as e:
        error_message = f'Scraping failed: {str(e)}'
        print(f"❌ Job {job_id} failed: {e}")
        
        # Update job status in database
        if job_id:
            from repositories.job_repository import update_job_status
            update_job_status(
                job_id,
                'failed',
                error_message,
                progress=scraping_status.get('progress', 0),
                error_message=str(e)
            )
        
        # Update in-memory status
        scraping_status.update({
            'progress': 0,
            'message': error_message,
            'results': None
        })
        
        # Keep error status for 5 minutes then reset
        time.sleep(300)
    
    finally:
        scraping_status['is_running'] = False

# Template functions
@app.template_filter('datetime')
def datetime_filter(value):
    """Format datetime for templates"""
    if value:
        try:
            dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
            return dt.strftime('%Y-%m-%d %H:%M:%S')
        except:
            return value
    return 'Never'

@app.template_filter('number')
def number_filter(value):
    """Format numbers for templates"""
    if isinstance(value, (int, float)):
        return f"{value:,}"
    return value

if __name__ == '__main__':
    # Ensure output directory exists
    os.makedirs(Config.OUTPUT_DIR, exist_ok=True)
    
    # Run Flask app
    app.run(
        host=Config.DASHBOARD_HOST,
        port=Config.DASHBOARD_PORT,
        debug=True
    )