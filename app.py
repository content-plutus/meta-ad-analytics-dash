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
# Lazy imports for heavy modules to avoid startup dependency issues
EnhancedMetaAdScraper = None

def _lazy_imports():
    global EnhancedMetaAdScraper
    if EnhancedMetaAdScraper is None:
        from enhanced_scraper import EnhancedMetaAdScraper as _Scraper
        EnhancedMetaAdScraper = _Scraper

app = Flask(__name__)
app.secret_key = 'your-secret-key-change-this-in-production'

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
    """API endpoint to get all competitors"""
    competitors = [comp.to_dict() for comp in Config.COMPETITORS]
    return jsonify(competitors)

@app.route('/api/competitors', methods=['POST'])
def api_add_competitor():
    """API endpoint to add a new competitor"""
    data = request.get_json()
    
    try:
        competitor = Competitor(
            name=data['name'],
            page_id=data['page_id'],
            facebook_url=data['facebook_url'],
            category=data.get('category', 'Unknown'),
            priority=data.get('priority', 'medium'),
            active=data.get('active', True)
        )
        
        Config.add_competitor(competitor)
        
        return jsonify({
            'success': True,
            'message': 'Competitor added successfully',
            'competitor': competitor.to_dict()
        })
        
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'Error adding competitor: {str(e)}'
        }), 400

@app.route('/api/competitors/<page_id>', methods=['PUT'])
def api_update_competitor(page_id):
    """API endpoint to update a competitor"""
    data = request.get_json()
    
    # Find and update competitor
    for i, comp in enumerate(Config.COMPETITORS):
        if comp.page_id == page_id:
            Config.COMPETITORS[i] = Competitor(
                name=data.get('name', comp.name),
                page_id=page_id,
                facebook_url=data.get('facebook_url', comp.facebook_url),
                category=data.get('category', comp.category),
                priority=data.get('priority', comp.priority),
                active=data.get('active', comp.active)
            )
            
            return jsonify({
                'success': True,
                'message': 'Competitor updated successfully',
                'competitor': Config.COMPETITORS[i].to_dict()
            })
    
    return jsonify({
        'success': False,
        'message': 'Competitor not found'
    }), 404

@app.route('/api/competitors/<page_id>', methods=['DELETE'])
def api_delete_competitor(page_id):
    """API endpoint to delete a competitor"""
    original_count = len(Config.COMPETITORS)
    Config.COMPETITORS = [comp for comp in Config.COMPETITORS if comp.page_id != page_id]
    
    if len(Config.COMPETITORS) < original_count:
        return jsonify({
            'success': True,
            'message': 'Competitor deleted successfully'
        })
    else:
        return jsonify({
            'success': False,
            'message': 'Competitor not found'
        }), 404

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
    """API endpoint to get scraping status"""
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

def run_scraping_background(selected_competitors, custom_params):
    """Run scraping process in background thread"""
    global scraping_status
    
    scraping_status.update({
        'is_running': True,
        'progress': 0,
        'message': 'Initializing scraper...',
        'start_time': datetime.now().isoformat(),
        'results': None
    })
    
    try:
        _lazy_imports()
        scraper = EnhancedMetaAdScraper()
        
        # Test API connection
        scraping_status.update({
            'progress': 10,
            'message': 'Testing API connection...'
        })
        
        if not scraper.test_api_connection():
            raise Exception("Failed to connect to Apify API")
        
        # Prepare competitors list
        scraping_status.update({
            'progress': 20,
            'message': 'Preparing competitor list...'
        })
        
        if selected_competitors:
            # Filter to selected competitors
            competitors = [comp for comp in Config.COMPETITORS if comp.page_id in selected_competitors]
        else:
            # Use all active competitors
            competitors = Config.get_active_competitors()
        
        if not competitors:
            raise Exception("No competitors selected for scraping")
        
        # Start scraping
        scraping_status.update({
            'progress': 30,
            'message': f'Scraping ads for {len(competitors)} competitors...'
        })
        
        ads_data = scraper.scrape_competitors(competitors, custom_params)
        
        # Process data
        scraping_status.update({
            'progress': 70,
            'message': 'Processing and analyzing data...'
        })
        
        processed_data = scraper.process_and_analyze(ads_data)
        
        # Complete
        scraping_status.update({
            'progress': 100,
            'message': 'Scraping completed successfully!',
            'results': {
                'total_ads': processed_data.get('total_ads', 0),
                'competitors_analyzed': len(processed_data.get('competitors', [])),
                'completion_time': datetime.now().isoformat()
            }
        })
        
        # Keep status for 5 minutes then reset
        time.sleep(300)
        
    except Exception as e:
        scraping_status.update({
            'progress': 0,
            'message': f'Scraping failed: {str(e)}',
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