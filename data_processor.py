"""
Data Processing Module for Meta Ad Library Competitive Intelligence System
Handles aggregation, normalization, and analysis of ad data from multiple competitors
"""
import json
import os
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
from collections import defaultdict, Counter
import pandas as pd
from config import Config, Competitor
from storage_manager import update_dashboard

class AdDataProcessor:
    """Processes and analyzes ad data from multiple competitors"""
    
    def __init__(self):
        self.raw_data = []
        self.processed_data = {}
        self.analytics = {}
        
    def load_raw_data(self, file_path: str = None) -> List[Dict]:
        """Load raw ad data from JSON file"""
        if not file_path:
            file_path = os.path.join(Config.OUTPUT_DIR, Config.RAW_DATA_FILE)
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                self.raw_data = json.load(f)
            print(f"Loaded {len(self.raw_data)} ad records from {file_path}")
            return self.raw_data
        except FileNotFoundError:
            print(f"Raw data file not found: {file_path}")
            return []
        except json.JSONDecodeError as e:
            print(f"Error parsing JSON file: {e}")
            return []
    
    def normalize_ad_data(self, ad_record: Dict) -> Dict:
        """Normalize a single ad record to standard format"""
        snapshot = ad_record.get('snapshot', {})
        
        # Extract key information
        normalized = {
            'ad_id': ad_record.get('ad_archive_id'),
            'page_id': ad_record.get('page_id'),
            'page_name': snapshot.get('page_name') or ad_record.get('page_name'),
            'advertiser_info': self._extract_advertiser_info(ad_record),
            
            # Ad Content
            'title': snapshot.get('title', ''),
            'body_text': snapshot.get('body', {}).get('text', ''),
            'cta_text': snapshot.get('cta_text', ''),
            'cta_type': snapshot.get('cta_type', ''),
            'caption': snapshot.get('caption', ''),
            'link_url': snapshot.get('link_url', ''),
            'link_description': snapshot.get('link_description', ''),
            
            # Creative Assets
            'display_format': snapshot.get('display_format', ''),
            'images': self._extract_images(snapshot),
            'videos': self._extract_videos(snapshot),
            'cards': snapshot.get('cards', []),
            
            # Campaign Info
            'is_active': ad_record.get('is_active', False),
            'start_date': ad_record.get('start_date_formatted'),
            'end_date': ad_record.get('end_date_formatted'),
            'platforms': ad_record.get('publisher_platform', []),
            'categories': snapshot.get('page_categories', []),
            
            # Engagement & Performance
            'page_likes': snapshot.get('page_like_count', 0),
            'reach_estimate': ad_record.get('reach_estimate'),
            'impressions': ad_record.get('impressions_with_index', {}),
            'spend': ad_record.get('spend'),
            'currency': ad_record.get('currency', ''),
            
            # Additional Data
            'extra_links': snapshot.get('extra_links', []),
            'extra_texts': snapshot.get('extra_texts', []),
            'ad_library_url': ad_record.get('ad_library_url', ''),
            'total_ads_by_page': ad_record.get('total', 0),
            'active_ads_by_page': ad_record.get('ads_count', 0),
            
            # Metadata
            'scraped_at': datetime.now().isoformat(),
            'competitor_info': self._get_competitor_info(ad_record.get('page_id'))
        }
        
        return normalized
    
    def _extract_advertiser_info(self, ad_record: Dict) -> Dict:
        """Extract advertiser information"""
        advertiser = ad_record.get('advertiser', {})
        page_info = advertiser.get('ad_library_page_info', {}).get('page_info', {})
        
        return {
            'page_alias': page_info.get('page_alias', ''),
            'page_category': page_info.get('page_category', ''),
            'page_verification': page_info.get('page_verification', ''),
            'ig_username': page_info.get('ig_username', ''),
            'ig_followers': page_info.get('ig_followers', 0),
            'ig_verification': page_info.get('ig_verification', False),
            'likes': page_info.get('likes', 0),
            'profile_photo': page_info.get('profile_photo', ''),
            'page_cover_photo': page_info.get('page_cover_photo', '')
        }
    
    def _extract_images(self, snapshot: Dict) -> List[Dict]:
        """Extract image information"""
        images = []
        
        # Main images
        for img in snapshot.get('images', []):
            images.append({
                'type': 'main',
                'original_url': img.get('original_image_url', ''),
                'resized_url': img.get('resized_image_url', ''),
                'watermarked_url': img.get('watermarked_resized_image_url', '')
            })
        
        # Card images
        for card in snapshot.get('cards', []):
            if card.get('original_image_url'):
                images.append({
                    'type': 'card',
                    'original_url': card.get('original_image_url', ''),
                    'resized_url': card.get('resized_image_url', ''),
                    'watermarked_url': card.get('watermarked_resized_image_url', '')
                })
        
        return images
    
    def _extract_videos(self, snapshot: Dict) -> List[Dict]:
        """Extract video information"""
        videos = []
        
        # Main videos
        for video in snapshot.get('videos', []):
            videos.append({
                'type': 'main',
                'hd_url': video.get('video_hd_url', ''),
                'sd_url': video.get('video_sd_url', ''),
                'preview_image': video.get('video_preview_image_url', '')
            })
        
        # Card videos
        for card in snapshot.get('cards', []):
            if card.get('video_hd_url'):
                videos.append({
                    'type': 'card',
                    'hd_url': card.get('video_hd_url', ''),
                    'sd_url': card.get('video_sd_url', ''),
                    'preview_image': card.get('video_preview_image_url', '')
                })
        
        return videos
    
    def _get_competitor_info(self, page_id: str) -> Dict:
        """Get competitor information from config"""
        competitor = Config.get_competitor_by_id(page_id)
        if competitor:
            return competitor.to_dict()
        return {}
    
    def process_all_data(self) -> Dict:
        """Process all raw data and generate analytics"""
        if not self.raw_data:
            print("No raw data to process")
            return {}
        
        # Normalize all records
        normalized_ads = []
        for ad in self.raw_data:
            try:
                normalized = self.normalize_ad_data(ad)
                normalized_ads.append(normalized)
            except Exception as e:
                print(f"Error processing ad {ad.get('ad_archive_id', 'unknown')}: {e}")
                continue
        
        self.processed_data = {
            'ads': normalized_ads,
            'total_ads': len(normalized_ads),
            'processed_at': datetime.now().isoformat(),
            'competitors': [comp.to_dict() for comp in Config.get_active_competitors()]
        }
        
        # Generate analytics
        self.analytics = self.generate_analytics(normalized_ads)
        
        return self.processed_data
    
    def generate_analytics(self, ads: List[Dict]) -> Dict:
        """Generate comprehensive analytics from processed ads"""
        analytics = {
            'overview': self._generate_overview(ads),
            'competitor_analysis': self._analyze_by_competitor(ads),
            'cta_analysis': self._analyze_ctas(ads),
            'format_analysis': self._analyze_formats(ads),
            'platform_analysis': self._analyze_platforms(ads),
            'temporal_analysis': self._analyze_temporal_patterns(ads),
            'content_analysis': self._analyze_content(ads)
        }
        
        return analytics
    
    def _generate_overview(self, ads: List[Dict]) -> Dict:
        """Generate overview statistics"""
        active_ads = [ad for ad in ads if ad['is_active']]
        
        return {
            'total_ads': len(ads),
            'active_ads': len(active_ads),
            'inactive_ads': len(ads) - len(active_ads),
            'unique_competitors': len(set(ad['page_name'] for ad in ads)),
            'unique_ctas': len(set(ad['cta_type'] for ad in ads if ad['cta_type'])),
            'unique_formats': len(set(ad['display_format'] for ad in ads if ad['display_format'])),
            'total_platforms': len(set(platform for ad in ads for platform in ad['platforms'])),
            'date_range': {
                'earliest_start': min((ad['start_date'] for ad in ads if ad['start_date']), default=None),
                'latest_end': max((ad['end_date'] for ad in ads if ad['end_date']), default=None)
            }
        }
    
    def _analyze_by_competitor(self, ads: List[Dict]) -> Dict:
        """Analyze ads by competitor"""
        competitor_stats = defaultdict(lambda: {
            'total_ads': 0,
            'active_ads': 0,
            'cta_types': Counter(),
            'formats': Counter(),
            'platforms': Counter(),
            'avg_page_likes': 0,
            'ig_followers': 0
        })
        
        for ad in ads:
            comp_name = ad['page_name']
            competitor_stats[comp_name]['total_ads'] += 1
            
            if ad['is_active']:
                competitor_stats[comp_name]['active_ads'] += 1
            
            if ad['cta_type']:
                competitor_stats[comp_name]['cta_types'][ad['cta_type']] += 1
            
            if ad['display_format']:
                competitor_stats[comp_name]['formats'][ad['display_format']] += 1
            
            for platform in ad['platforms']:
                competitor_stats[comp_name]['platforms'][platform] += 1
            
            # Update social metrics (take latest values)
            competitor_stats[comp_name]['avg_page_likes'] = ad['page_likes']
            competitor_stats[comp_name]['ig_followers'] = ad['advertiser_info']['ig_followers']
        
        # Convert Counters to regular dicts for JSON serialization
        for comp_name in competitor_stats:
            competitor_stats[comp_name]['cta_types'] = dict(competitor_stats[comp_name]['cta_types'])
            competitor_stats[comp_name]['formats'] = dict(competitor_stats[comp_name]['formats'])
            competitor_stats[comp_name]['platforms'] = dict(competitor_stats[comp_name]['platforms'])
        
        return dict(competitor_stats)
    
    def _analyze_ctas(self, ads: List[Dict]) -> Dict:
        """Analyze call-to-action patterns"""
        cta_counter = Counter(ad['cta_type'] for ad in ads if ad['cta_type'])
        cta_by_competitor = defaultdict(Counter)
        
        for ad in ads:
            if ad['cta_type']:
                cta_by_competitor[ad['page_name']][ad['cta_type']] += 1
        
        return {
            'overall_distribution': dict(cta_counter),
            'by_competitor': {k: dict(v) for k, v in cta_by_competitor.items()},
            'most_popular': cta_counter.most_common(5)
        }
    
    def _analyze_formats(self, ads: List[Dict]) -> Dict:
        """Analyze ad format patterns"""
        format_counter = Counter(ad['display_format'] for ad in ads if ad['display_format'])
        format_by_competitor = defaultdict(Counter)
        
        for ad in ads:
            if ad['display_format']:
                format_by_competitor[ad['page_name']][ad['display_format']] += 1
        
        return {
            'overall_distribution': dict(format_counter),
            'by_competitor': {k: dict(v) for k, v in format_by_competitor.items()},
            'most_popular': format_counter.most_common(5)
        }
    
    def _analyze_platforms(self, ads: List[Dict]) -> Dict:
        """Analyze platform distribution"""
        platform_counter = Counter()
        platform_by_competitor = defaultdict(Counter)
        
        for ad in ads:
            for platform in ad['platforms']:
                platform_counter[platform] += 1
                platform_by_competitor[ad['page_name']][platform] += 1
        
        return {
            'overall_distribution': dict(platform_counter),
            'by_competitor': {k: dict(v) for k, v in platform_by_competitor.items()},
            'most_popular': platform_counter.most_common()
        }
    
    def _analyze_temporal_patterns(self, ads: List[Dict]) -> Dict:
        """Analyze temporal patterns in ad campaigns"""
        # This is a simplified version - could be expanded with more sophisticated time series analysis
        active_campaigns = [ad for ad in ads if ad['is_active']]
        
        return {
            'active_campaigns': len(active_campaigns),
            'campaign_durations': self._calculate_campaign_durations(ads),
            'seasonal_patterns': {}  # Placeholder for future implementation
        }
    
    def _calculate_campaign_durations(self, ads: List[Dict]) -> Dict:
        """Calculate campaign duration statistics"""
        durations = []
        for ad in ads:
            if ad['start_date'] and ad['end_date']:
                try:
                    start = datetime.fromisoformat(ad['start_date'].replace(' ', 'T'))
                    end = datetime.fromisoformat(ad['end_date'].replace(' ', 'T'))
                    duration = (end - start).days
                    durations.append(duration)
                except:
                    continue
        
        if durations:
            return {
                'avg_duration_days': sum(durations) / len(durations),
                'min_duration_days': min(durations),
                'max_duration_days': max(durations),
                'total_campaigns_with_duration': len(durations)
            }
        return {}
    
    def _analyze_content(self, ads: List[Dict]) -> Dict:
        """Analyze content patterns"""
        # Basic content analysis - could be expanded with NLP
        word_counts = []
        hashtag_counter = Counter()
        
        for ad in ads:
            text = ad['body_text']
            if text:
                word_counts.append(len(text.split()))
                # Extract hashtags
                hashtags = [word for word in text.split() if word.startswith('#')]
                hashtag_counter.update(hashtags)
        
        return {
            'avg_word_count': sum(word_counts) / len(word_counts) if word_counts else 0,
            'popular_hashtags': hashtag_counter.most_common(10),
            'total_ads_with_text': len(word_counts)
        }
    
    def save_processed_data(self, file_path: str = None):
        """Save processed data to JSON file"""
        if not file_path:
            os.makedirs(Config.OUTPUT_DIR, exist_ok=True)
            file_path = os.path.join(Config.OUTPUT_DIR, Config.PROCESSED_DATA_FILE)
        
        combined_data = {
            'processed_data': self.processed_data,
            'analytics': self.analytics
        }
        
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(combined_data, f, indent=2, ensure_ascii=False)
        
        print(f"Processed data saved to {file_path}")
    
    def save_dashboard_data(self, file_path: str = None):
        """Save data optimized for dashboard consumption using storage manager"""
        # Create dashboard-optimized data structure
        dashboard_data = {
            'summary': self.analytics.get('overview', {}),
            'competitors': self.analytics.get('competitor_analysis', {}),
            'charts': {
                'cta_distribution': self.analytics.get('cta_analysis', {}).get('overall_distribution', {}),
                'format_distribution': self.analytics.get('format_analysis', {}).get('overall_distribution', {}),
                'platform_distribution': self.analytics.get('platform_analysis', {}).get('overall_distribution', {})
            },
            'ads': self.processed_data.get('ads', []),
            'processing_info': {
                'processed_at': self.processed_data.get('processed_at'),
                'total_ads': self.processed_data.get('total_ads', 0),
                'competitors_count': len(self.processed_data.get('competitors', []))
            }
        }
        
        # Use storage manager for coordinated file management
        saved_path = update_dashboard(dashboard_data)
        print(f"Dashboard data saved via storage manager: {saved_path}")

if __name__ == "__main__":
    # Example usage
    processor = AdDataProcessor()
    processor.load_raw_data("data/raw_ads_20251017_175941.json")  # Load from latest file with 101 ads
    processor.process_all_data()
    processor.save_processed_data()
    processor.save_dashboard_data()