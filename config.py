"""
Configuration file for Meta Ad Library Competitive Intelligence System
"""
import os
from typing import List, Dict, Any
from dataclasses import dataclass
from datetime import datetime, timedelta
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

@dataclass
class Competitor:
    """Represents a competitor to track"""
    name: str
    page_id: str
    facebook_url: str
    category: str = "Unknown"
    priority: str = "medium"  # high, medium, low
    active: bool = True
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "page_id": self.page_id,
            "facebook_url": self.facebook_url,
            "category": self.category,
            "priority": self.priority,
            "active": self.active
        }

class Config:
    """Main configuration class"""
    
    # Database Configuration
    USE_DATABASE = True  # Set to False to use hardcoded competitors only
    
    # API Configuration
    APIFY_API_TOKEN = os.getenv("APIFY_API_TOKEN")
    APIFY_ACTOR_ID = "XtaWFhbtfxyzqrFmd"  # Facebook Ads Library Scraper
    GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
    
    # Default Scraping Parameters
    DEFAULT_COUNTRY_CODE = "ALL"
    DEFAULT_ACTIVE_STATUS = "all"  # all, active, inactive
    DEFAULT_AD_COUNT = 100
    DEFAULT_PERIOD = ""  # "", "last24h", "last7d", "last30d"
    
    # Competitors Database
    COMPETITORS = [
        Competitor(
            name="VG Learning Destination",
            page_id="307944435735877",
            facebook_url="https://www.facebook.com/VGLDCA/",
            category="Education - Finance",
            priority="high"
        ),
        Competitor(
            name="Imarticus Learning",
            page_id="444407545581102", 
            facebook_url="https://www.facebook.com/ImarticusLearning/",
            category="Education - Finance",
            priority="high"
        ),
        Competitor(
            name="Unacademy",
            page_id="910751708974597",
            facebook_url="https://www.facebook.com/unacademy/",
            category="Education - General",
            priority="medium"
        )
    ]
    
    # Data Processing Configuration
    OUTPUT_DIR = "data"
    RAW_DATA_FILE = "raw_ads_data.json"
    PROCESSED_DATA_FILE = "processed_ads_data.json"
    DASHBOARD_DATA_FILE = "dashboard_data.json"
    
    # Dashboard Configuration
    DASHBOARD_PORT = int(os.getenv("DASHBOARD_PORT", "9999"))
    DASHBOARD_HOST = os.getenv("DASHBOARD_HOST", "localhost")
    
    # Analysis Configuration
    ANALYSIS_METRICS = [
        "ad_count_by_competitor",
        "cta_distribution",
        "ad_format_distribution", 
        "platform_distribution",
        "campaign_duration_analysis",
        "creative_asset_analysis",
        "performance_trends"
    ]
    
    @classmethod
    def get_active_competitors(cls) -> List[Competitor]:
        """Get list of active competitors from database or fallback to config"""
        if cls.USE_DATABASE:
            try:
                from repositories.competitor_repository import get_all_competitors
                db_competitors = get_all_competitors(active_only=True)
                # Convert database models to config dataclass format
                return [comp.to_config_competitor() for comp in db_competitors]
            except Exception as e:
                print(f"Database error, falling back to config competitors: {e}")
                # Fall through to hardcoded competitors
        
        # Fallback to hardcoded competitors
        return [comp for comp in cls.COMPETITORS if comp.active]
    
    @classmethod
    def get_competitor_by_id(cls, page_id: str) -> Competitor:
        """Get competitor by page ID from database or fallback to config"""
        if cls.USE_DATABASE:
            try:
                from repositories.competitor_repository import get_competitor_by_page_id
                db_competitor = get_competitor_by_page_id(page_id)
                if db_competitor:
                    return db_competitor.to_config_competitor()
            except Exception as e:
                print(f"Database error, falling back to config competitors: {e}")
                # Fall through to hardcoded competitors
        
        # Fallback to hardcoded competitors
        for comp in cls.COMPETITORS:
            if comp.page_id == page_id:
                return comp
        return None
    
    @classmethod
    def add_competitor(cls, competitor: Competitor):
        """Add new competitor to tracking list"""
        cls.COMPETITORS.append(competitor)
    
    @classmethod
    def get_apify_urls(cls) -> List[Dict[str, str]]:
        """Generate Apify URLs for active competitors"""
        urls = []
        for comp in cls.get_active_competitors():
            url = f"https://www.facebook.com/ads/library/?active_status={cls.DEFAULT_ACTIVE_STATUS}&ad_type=all&country=IN&is_targeted_country=false&media_type=all&search_type=page&view_all_page_id={comp.page_id}"
            urls.append({"url": url})
        return urls
    
    @classmethod
    def get_scraping_config(cls) -> Dict[str, Any]:
        """Get complete scraping configuration"""
        return {
            "urls": cls.get_apify_urls(),
            "count": cls.DEFAULT_AD_COUNT,
            "period": cls.DEFAULT_PERIOD,
            "scrapePageAds.activeStatus": cls.DEFAULT_ACTIVE_STATUS,
            "scrapePageAds.countryCode": cls.DEFAULT_COUNTRY_CODE,
        }