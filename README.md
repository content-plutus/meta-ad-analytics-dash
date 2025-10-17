# Meta Ad Library Competitive Intelligence System

A comprehensive web-based platform for monitoring and analyzing Meta (Facebook/Instagram) advertisements from multiple competitors simultaneously. This system overcomes the limitations of Meta's Ad Library by enabling cross-competitor analysis and industry-wide trend identification.

## 🚀 Features

### Core Functionality
- **Multi-Competitor Monitoring**: Track ads from unlimited competitors simultaneously
- **Comprehensive Data Collection**: Scrape ad creatives, CTAs, formats, performance metrics, and campaign durations
- **Interactive Dashboard**: Real-time visualization with charts, filters, and comparative analysis
- **Competitor Management**: Easy-to-use interface for adding, editing, and managing competitor lists
- **Configurable Scraping**: Flexible parameters for time ranges, ad counts, and filtering options

### Analytics & Insights
- **Platform Distribution**: Analyze ad presence across Facebook, Instagram, Messenger, and Audience Network
- **CTA Analysis**: Track call-to-action trends and effectiveness
- **Format Analysis**: Monitor ad format preferences (image, video, carousel, etc.)
- **Temporal Patterns**: Identify campaign timing and duration trends
- **Content Analysis**: Basic text analysis and hashtag tracking
- **Competitor Comparison**: Side-by-side performance metrics

### Technical Features
- **Scalable Architecture**: Built with Flask and modular design
- **Data Processing Pipeline**: Automated normalization and aggregation
- **Real-time Updates**: Live scraping progress monitoring
- **Export Capabilities**: JSON data export for further analysis
- **Responsive Design**: Mobile-friendly interface

## 🛠 Installation & Setup

### Prerequisites
- Python 3.8 or higher
- Apify account and API token
- Modern web browser

### 1. Clone the Repository
```bash
git clone <repository-url>
cd meta-ad-scraper
```

### 2. Create Virtual Environment
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

### 3. Install Dependencies
```bash
pip install -r requirements.txt
```

### 4. Environment Configuration
Create a `.env` file in the project root:
```env
APIFY_API_TOKEN=your_apify_api_token_here
GEMINI_API_KEY=your_gemini_api_key_here  # Optional, for future AI features
```

### 5. Configure Competitors
Edit `config.py` to add your competitors:
```python
COMPETITORS = [
    Competitor(
        name="Competitor Name",
        page_id="facebook_page_id",
        facebook_url="https://www.facebook.com/CompanyPage/",
        category="Industry Category",
        priority="high"
    ),
    # Add more competitors...
]
```

### 6. Run the Application
```bash
python app.py
```

The application will be available at `http://localhost:8080`

## 📖 Usage Guide

### Getting Started

1. **Access the Dashboard**: Navigate to `http://localhost:8080`
2. **Manage Competitors**: Go to the Competitors page to add/edit competitor information
3. **Configure Scraping**: Use the Scraping page to set parameters and start data collection
4. **Analyze Results**: Return to the Dashboard to view insights and analytics

### Adding Competitors

1. Navigate to the **Competitors** page
2. Click **"Add Competitor"**
3. Fill in the required information:
   - **Name**: Company/brand name
   - **Page ID**: Facebook page ID (found in Ad Library URLs)
   - **Facebook URL**: Direct link to Facebook page
   - **Category**: Industry classification
   - **Priority**: Monitoring importance (high/medium/low)
   - **Status**: Active/inactive for scraping

### Running Scraping Jobs

1. Go to the **Scraping** page
2. Select competitors to monitor
3. Configure parameters:
   - **Ads per Competitor**: Number of ads to collect
   - **Time Period**: Date range filter
   - **Ad Status**: Active/inactive/all ads
   - **Country**: Geographic targeting
4. Click **"Start Scraping"**
5. Monitor progress in real-time

### Analyzing Data

The Dashboard provides multiple views:

- **Metrics Overview**: Key statistics and counts
- **Interactive Charts**: Platform, CTA, and format distributions
- **Competitor Comparison**: Side-by-side performance metrics
- **Ad Gallery**: Visual grid of recent advertisements
- **Filtering Options**: Search and filter by various criteria

## 🏗 System Architecture

### Components

1. **Web Interface** (`app.py`): Flask-based web application
2. **Data Scraper** (`enhanced_scraper.py`): Apify integration and data collection
3. **Data Processor** (`data_processor.py`): Normalization and analytics generation
4. **Configuration** (`config.py`): System settings and competitor management
5. **Templates**: HTML templates for web interface

### Data Flow

```
Competitors → Apify Scraper → Raw Data → Data Processor → Analytics → Dashboard
```

### File Structure

```
meta-ad-scraper/
├── app.py                 # Flask web application
├── config.py             # Configuration and competitor management
├── enhanced_scraper.py   # Enhanced Apify scraper
├── data_processor.py     # Data processing and analytics
├── requirements.txt      # Python dependencies
├── templates/           # HTML templates
│   ├── base.html
│   ├── dashboard.html
│   ├── competitors.html
│   └── scraping.html
├── data/               # Output directory (created automatically)
└── README.md
```

## 🔧 Configuration Options

### Scraping Parameters

- **Ad Count**: 1-1000 ads per competitor
- **Time Periods**: All time, last 24h, 7d, 30d
- **Ad Status**: All, active only, inactive only
- **Countries**: Global or specific country targeting
- **Detail Level**: Basic or comprehensive data collection

### Advanced Options

- **Request Delays**: Rate limiting configuration
- **Retry Attempts**: Error handling settings
- **Custom Parameters**: Additional Apify actor parameters

## 📊 Data Schema

### Ad Record Structure

```json
{
  "ad_id": "unique_identifier",
  "page_name": "advertiser_name",
  "title": "ad_title",
  "body_text": "ad_content",
  "cta_type": "call_to_action",
  "display_format": "IMAGE|VIDEO|CAROUSEL",
  "platforms": ["FACEBOOK", "INSTAGRAM"],
  "is_active": true,
  "start_date": "2024-01-01T00:00:00",
  "end_date": "2024-12-31T23:59:59",
  "images": [...],
  "advertiser_info": {...},
  "competitor_info": {...}
}
```

## 🚨 Troubleshooting

### Common Issues

1. **Apify API Errors**
   - Verify API token in `.env` file
   - Check Apify account credits and limits
   - Ensure actor ID is correct

2. **No Data Returned**
   - Verify competitor page IDs are correct
   - Check if competitors have active ads
   - Review scraping parameters

3. **Slow Performance**
   - Reduce ads per competitor
   - Increase request delays
   - Use time period filters

4. **Memory Issues**
   - Process smaller batches
   - Clear old data files
   - Restart the application

### Debug Mode

Run with debug enabled:
```bash
export FLASK_DEBUG=1
python app.py
```

## 🔒 Security Considerations

- Store API tokens securely in environment variables
- Don't commit sensitive data to version control
- Use HTTPS in production environments
- Implement rate limiting for API endpoints
- Regular security updates for dependencies

## 🚀 Future Enhancements

### Planned Features

- **AI-Powered Insights**: Automated trend detection and recommendations
- **Advanced Analytics**: Sentiment analysis and performance prediction
- **Scheduling**: Automated recurring scraping jobs
- **Alerts**: Notifications for competitor activity changes
- **API Integration**: RESTful API for external integrations
- **Multi-User Support**: User authentication and role management
- **Data Export**: CSV, Excel, and PDF report generation

### Scalability Improvements

- Database integration (PostgreSQL/MongoDB)
- Caching layer (Redis)
- Background job processing (Celery)
- Container deployment (Docker)
- Cloud deployment options

## 📄 License

This project is licensed under the MIT License - see the LICENSE file for details.

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## 📞 Support

For issues and questions:
- Create an issue on GitHub
- Check the troubleshooting section
- Review Apify documentation for scraping issues

## 🙏 Acknowledgments

- **Apify**: For providing the web scraping infrastructure
- **Meta**: For maintaining the Ad Library transparency initiative
- **Flask Community**: For the excellent web framework
- **Chart.js**: For beautiful data visualizations

---

**Note**: This tool is designed for competitive intelligence and research purposes. Please ensure compliance with Meta's terms of service and applicable laws when using this system.