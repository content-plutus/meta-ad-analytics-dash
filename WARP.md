# WARP.md

This file provides guidance to WARP (warp.dev) when working with code in this repository.

## Common Commands

### Setup and Installation
```bash
# Create and activate virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### Environment Configuration
```bash
# Copy and configure environment variables
cp .env.example .env

# Set required variables
export APIFY_API_TOKEN="your_apify_api_token_here"
export GEMINI_API_KEY="your_gemini_api_key_here"  # Optional for AI features

# Database URL (SQLite default). For Postgres, see docs/DEPLOYMENT.md
export DATABASE_URL="sqlite:///data/meta_ads.db"
```

### Running the Application
```bash
# Start the Flask development server
python app.py

# The application will be available at http://localhost:8080
```

### Scraping Commands
```bash
# Run full scraping pipeline via command line
python enhanced_scraper.py

# Run simple Apify scraper directly
python apify_scraper.py

# Process existing raw data
python data_processor.py
```

### Testing
```bash
# Run comprehensive validation suite
python test_system_validation.py

# Or run targeted checks
python -c "from enhanced_scraper import EnhancedMetaAdScraper; scraper = EnhancedMetaAdScraper(); print(scraper.test_api_connection())"
```

## High-Level Architecture

### Flask Application Structure
- **Single-file Flask app** (`app.py`) with integrated routing and templates
- **No blueprints** - all routes defined in main app file
- **Template-based UI** using Jinja2 templates with Bootstrap styling
- **RESTful API endpoints** for AJAX interactions from frontend

### Scraping System
- **Enhanced Scraper** (`enhanced_scraper.py`) - Main orchestrator using Apify client
- **Data Processor** (`data_processor.py`) - Normalizes and analyzes scraped ad data
- **Configuration Management** (`config.py`) - Competitor definitions and scraping parameters
- **Apify Integration** - Uses Facebook Ads Library Scraper actor (ID: XtaWFhbtfxyzqrFmd)

### Data Storage
- **Hybrid storage**: database for metadata + files for raw/processed data
- **Database**: SQLite by default (PostgreSQL-ready via `DATABASE_URL`)
- **Raw data** stored as timestamped JSON files (`raw_ads_YYYYMMDD_HHMMSS.json`)
- **Processed data** in `processed_ads_data.json` and `dashboard_data.json`
- **Background processing** via threading (no task queue system)

## Configuration and Environment

### Required Environment Variables
```bash
APIFY_API_TOKEN=your_apify_token_here    # Required for scraping
GEMINI_API_KEY=your_gemini_key_here     # Optional for future AI features
```

### Key Configuration Points
- **Competitors** defined in `config.py` as `Competitor` dataclass instances
- **Scraping parameters** configurable via `Config` class defaults
- **Web server** runs on `localhost:8080` by default
- **Debug mode** enabled by default in development

## Data Flow and Processing Pipeline

1. **Trigger Scraping** - User initiates via web interface (`/scraping` page) or CLI
2. **Background Job** - Threading-based background task (`run_scraping_background`)  
3. **Apify Execution** - Enhanced scraper calls Apify actor with competitor URLs
4. **Data Collection** - Raw ad data retrieved from Apify dataset
5. **Normalization** - Data processor normalizes ad records (`normalize_ad_data`)
6. **Analytics Generation** - Comprehensive analytics computed (`generate_analytics`)
7. **File Persistence** - Results saved to JSON files in `data/` directory
8. **Dashboard Update** - Web interface consumes processed data via API endpoints

## Web Interface and API Endpoints

### Page Routes
- `GET /` - Main dashboard with analytics and visualizations
- `GET /competitors` - Competitor management interface  
- `GET /scraping` - Scraping configuration and execution page

### API Endpoints
- `GET /api/competitors` - Retrieve all competitors
- `POST /api/competitors` - Add new competitor
- `PUT /api/competitors/<page_id>` - Update existing competitor
- `DELETE /api/competitors/<page_id>` - Remove competitor
- `POST /api/scrape` - Start scraping process in background
- `GET /api/scrape/status` - Get real-time scraping progress
- `GET /api/jobs/recent` - Recent job history
- `GET /api/jobs/statistics` - Job statistics summary
- `GET /api/storage/statistics` - Storage usage and health
- `POST /api/storage/cleanup` - Clean up old files (with archival)
- `POST /api/storage/backup` - Create database backup
- `POST /api/maintenance/cleanup` - Run cleanup operations
- `GET /api/maintenance/recommendations` - Get cleanup recommendations
- `GET /api/dashboard-data` - Get processed data for dashboard
- `GET /api/analytics` - Get detailed analytics data

## Key Files and Their Roles

- **`app.py`** - Main Flask application with all routes and background task management
- **`enhanced_scraper.py`** - Primary scraper orchestrating Apify calls and data processing  
- **`data_processor.py`** - Data normalization, analytics generation, and file I/O operations
- **`config.py`** - Configuration management and competitor database definitions
- **`apify_scraper.py`** - Simple standalone Apify scraper example
- **`templates/`** - Jinja2 HTML templates (base.html, dashboard.html, competitors.html, scraping.html)
- **`data/`** - Output directory for all scraped and processed data files
- **`requirements.txt`** - Python package dependencies

## Apify Integration Details

### Actor Configuration
- **Actor ID**: `XtaWFhbtfxyzqrFmd` (Facebook Ads Library Scraper)
- **Input Format**: URLs to Meta Ad Library pages with competitor page IDs
- **Output**: Ad records with creative assets, campaign info, and performance data

### Data Processing Flow
```python
# Example scraping call
scraper = EnhancedMetaAdScraper()
ads_data = scraper.scrape_competitors()  # Uses active competitors from config
processed_data = scraper.process_and_analyze(ads_data)
```

### Rate Limiting and Error Handling
- **API Connection Testing** via `test_api_connection()` method
- **Background task monitoring** with progress tracking and status updates
- **Error recovery** with detailed exception handling and user feedback

## Development Notes

### Adding New Competitors
Update the `COMPETITORS` list in `config.py` with new `Competitor` instances including:
- Company name and Facebook page ID
- Category and priority classification  
- Facebook URL and active status

### Extending Analytics
Add new metrics to `ANALYSIS_METRICS` in `config.py` and implement corresponding methods in `AdDataProcessor.generate_analytics()`.

### Frontend Modifications
Templates use Bootstrap 5 with Chart.js for visualizations. Custom CSS defined in `base.html` template.