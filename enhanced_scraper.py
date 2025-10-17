"""
Enhanced Meta Ad Library Scraper
Supports multiple competitors, configurable parameters, and robust data handling
"""
import json
import os
import time
from datetime import datetime
from typing import List, Dict, Any, Optional
from apify_client import ApifyClient
from config import Config, Competitor
from data_processor import AdDataProcessor

class EnhancedMetaAdScraper:
    """Enhanced scraper for Meta Ad Library with multi-competitor support"""
    
    def __init__(self, api_token: str = None):
        self.api_token = api_token or Config.APIFY_API_TOKEN
        self.client = ApifyClient(self.api_token)
        self.processor = AdDataProcessor()
        
        # Ensure output directory exists
        os.makedirs(Config.OUTPUT_DIR, exist_ok=True)
        
    def scrape_competitors(self, 
                          competitors: List[Competitor] = None,
                          custom_params: Dict[str, Any] = None,
                          save_raw: bool = True) -> List[Dict]:
        """
        Scrape ads for multiple competitors
        
        Args:
            competitors: List of competitors to scrape (defaults to active competitors from config)
            custom_params: Custom scraping parameters to override defaults
            save_raw: Whether to save raw data to file
            
        Returns:
            List of ad records
        """
        if competitors is None:
            competitors = Config.get_active_competitors()
        
        if not competitors:
            raise ValueError("No competitors specified for scraping")
        
        print(f"Starting scrape for {len(competitors)} competitors...")
        
        # Prepare scraping configuration
        scrape_config = Config.get_scraping_config()
        
        # Override URLs if specific competitors provided
        if competitors != Config.get_active_competitors():
            scrape_config["urls"] = self._generate_urls_for_competitors(competitors)
        
        # Apply custom parameters
        if custom_params:
            scrape_config.update(custom_params)
        
        print(f"Scraping configuration: {json.dumps(scrape_config, indent=2)}")
        
        try:
            # Run the Apify actor
            print("Starting Apify actor...")
            run = self.client.actor(Config.APIFY_ACTOR_ID).call(run_input=scrape_config)
            
            print(f"Actor run completed. Run ID: {run.get('id', 'unknown')}")
            print(f"Status: {run.get('status', 'unknown')}")
            
            # Fetch results
            dataset_id = run["defaultDatasetId"]
            print(f"Fetching results from dataset: {dataset_id}")
            
            ads_data = []
            for item in self.client.dataset(dataset_id).iterate_items():
                ads_data.append(item)
            
            print(f"Successfully scraped {len(ads_data)} ad records")
            
            # Add metadata
            for ad in ads_data:
                ad['scraped_at'] = datetime.now().isoformat()
                ad['scrape_run_id'] = run.get('id')
            
            # Save raw data if requested
            if save_raw:
                self.save_raw_data(ads_data)
            
            return ads_data
            
        except Exception as e:
            print(f"Error during scraping: {str(e)}")
            raise
    
    def _generate_urls_for_competitors(self, competitors: List[Competitor]) -> List[Dict[str, str]]:
        """Generate Apify URLs for specific competitors"""
        urls = []
        for comp in competitors:
            url = f"https://www.facebook.com/ads/library/?active_status={Config.DEFAULT_ACTIVE_STATUS}&ad_type=all&country=IN&is_targeted_country=false&media_type=all&search_type=page&view_all_page_id={comp.page_id}"
            urls.append({"url": url})
        return urls
    
    def scrape_single_competitor(self, 
                                competitor: Competitor,
                                custom_params: Dict[str, Any] = None) -> List[Dict]:
        """
        Scrape ads for a single competitor
        
        Args:
            competitor: Competitor to scrape
            custom_params: Custom scraping parameters
            
        Returns:
            List of ad records for the competitor
        """
        return self.scrape_competitors([competitor], custom_params)
    
    def scrape_by_page_ids(self, 
                          page_ids: List[str],
                          custom_params: Dict[str, Any] = None) -> List[Dict]:
        """
        Scrape ads by Facebook page IDs
        
        Args:
            page_ids: List of Facebook page IDs
            custom_params: Custom scraping parameters
            
        Returns:
            List of ad records
        """
        # Create temporary competitor objects
        temp_competitors = []
        for i, page_id in enumerate(page_ids):
            temp_competitor = Competitor(
                name=f"Competitor_{i+1}",
                page_id=page_id,
                facebook_url=f"https://www.facebook.com/page/{page_id}",
                category="Unknown"
            )
            temp_competitors.append(temp_competitor)
        
        return self.scrape_competitors(temp_competitors, custom_params, save_raw=False)
    
    def save_raw_data(self, ads_data: List[Dict], file_path: str = None):
        """Save raw scraped data to JSON file"""
        if not file_path:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            file_path = os.path.join(Config.OUTPUT_DIR, f"raw_ads_{timestamp}.json")
        
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(ads_data, f, indent=2, ensure_ascii=False)
        
        print(f"Raw data saved to: {file_path}")
        return file_path
    
    def process_and_analyze(self, ads_data: List[Dict] = None) -> Dict:
        """
        Process raw data and generate analytics
        
        Args:
            ads_data: Raw ads data (if None, will load from latest raw file)
            
        Returns:
            Processed data with analytics
        """
        if ads_data is None:
            # Load from most recent raw data file
            ads_data = self._load_latest_raw_data()
        
        if not ads_data:
            raise ValueError("No data available for processing")
        
        # Set raw data in processor
        self.processor.raw_data = ads_data
        
        # Process and analyze
        processed_data = self.processor.process_all_data()
        
        # Save processed data
        self.processor.save_processed_data()
        self.processor.save_dashboard_data()
        
        return processed_data
    
    def _load_latest_raw_data(self) -> List[Dict]:
        """Load the most recent raw data file"""
        raw_files = [f for f in os.listdir(Config.OUTPUT_DIR) if f.startswith('raw_ads_') and f.endswith('.json')]
        
        if not raw_files:
            print("No raw data files found")
            return []
        
        # Sort by filename (timestamp) and get the latest
        latest_file = sorted(raw_files)[-1]
        file_path = os.path.join(Config.OUTPUT_DIR, latest_file)
        
        print(f"Loading raw data from: {file_path}")
        
        with open(file_path, 'r', encoding='utf-8') as f:
            return json.load(f)
    
    def run_full_pipeline(self, 
                         competitors: List[Competitor] = None,
                         custom_params: Dict[str, Any] = None) -> Dict:
        """
        Run the complete scraping and analysis pipeline
        
        Args:
            competitors: List of competitors to scrape
            custom_params: Custom scraping parameters
            
        Returns:
            Complete processed data with analytics
        """
        print("=== Starting Full Meta Ad Scraping Pipeline ===")
        
        # Step 1: Scrape data
        print("\n1. Scraping ad data...")
        ads_data = self.scrape_competitors(competitors, custom_params)
        
        # Step 2: Process and analyze
        print("\n2. Processing and analyzing data...")
        processed_data = self.process_and_analyze(ads_data)
        
        print(f"\n=== Pipeline Complete ===")
        print(f"Total ads processed: {processed_data.get('total_ads', 0)}")
        print(f"Competitors analyzed: {len(processed_data.get('competitors', []))}")
        
        return processed_data
    
    def get_competitor_summary(self) -> Dict:
        """Get summary of all configured competitors"""
        competitors = Config.get_active_competitors()
        
        summary = {
            'total_competitors': len(competitors),
            'active_competitors': len([c for c in competitors if c.active]),
            'competitors_by_category': {},
            'competitors_by_priority': {},
            'competitor_list': []
        }
        
        for comp in competitors:
            # By category
            if comp.category not in summary['competitors_by_category']:
                summary['competitors_by_category'][comp.category] = 0
            summary['competitors_by_category'][comp.category] += 1
            
            # By priority
            if comp.priority not in summary['competitors_by_priority']:
                summary['competitors_by_priority'][comp.priority] = 0
            summary['competitors_by_priority'][comp.priority] += 1
            
            # Competitor details
            summary['competitor_list'].append({
                'name': comp.name,
                'page_id': comp.page_id,
                'category': comp.category,
                'priority': comp.priority,
                'active': comp.active
            })
        
        return summary
    
    def test_api_connection(self) -> bool:
        """Test connection to Apify API"""
        try:
            # Get user info to test connection
            user_info = self.client.user().get()
            print(f"API connection successful. User: {user_info.get('username', 'Unknown')}")
            return True
        except Exception as e:
            print(f"API connection failed: {str(e)}")
            return False

def main():
    """Main function for command-line usage"""
    scraper = EnhancedMetaAdScraper()
    
    # Test API connection
    if not scraper.test_api_connection():
        print("Failed to connect to Apify API. Please check your API token.")
        return
    
    # Show competitor summary
    print("\n=== Competitor Summary ===")
    summary = scraper.get_competitor_summary()
    print(f"Total competitors configured: {summary['total_competitors']}")
    print(f"Active competitors: {summary['active_competitors']}")
    print("\nCompetitors by category:")
    for category, count in summary['competitors_by_category'].items():
        print(f"  {category}: {count}")
    
    # Run full pipeline
    try:
        result = scraper.run_full_pipeline()
        print(f"\nPipeline completed successfully!")
        print(f"Check the '{Config.OUTPUT_DIR}' directory for output files.")
        
    except Exception as e:
        print(f"Pipeline failed: {str(e)}")

if __name__ == "__main__":
    main()