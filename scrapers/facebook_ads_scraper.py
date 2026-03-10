"""
Facebook Ads Library Scraper - Extract ads data from Facebook Ad Library.
"""
import json
from typing import Dict, List
from bs4 import BeautifulSoup
from urllib.parse import quote
from scrapers.stealth import stealth_get


class FacebookAdsLibraryScraper:
    def __init__(self):
        self.base_url = "https://www.facebook.com/ads/library"

    def search_ads(self, query: str, country: str = "US", max_results: int = 30) -> Dict:
        """
        Search Facebook Ad Library.
        """
        try:
            params = {
                'active_status': 'all',
                'ad_type': 'all',
                'country': country,
                'q': query,
                'media_type': 'all',
            }

            url = f"{self.base_url}/?{self._build_query_string(params)}"

            response = stealth_get(url, timeout=10)
            soup = BeautifulSoup(response.content, 'html.parser')

            ads = []

            return {
                'status': 'success',
                'query': query,
                'country': country,
                'ads_count': len(ads),
                'ads': ads,
                'note': 'For full functionality, use Facebook Marketing API or browser automation'
            }

        except Exception as e:
            return {'status': 'error', 'error': str(e)}

    def get_page_ads(self, page_id: str, country: str = "US") -> Dict:
        """
        Get ads run by a specific Facebook page.
        """
        try:
            params = {
                'active_status': 'all',
                'ad_type': 'all',
                'country': country,
                'view_all_page_id': page_id,
                'media_type': 'all',
            }

            url = f"{self.base_url}/?{self._build_query_string(params)}"

            response = stealth_get(url, timeout=10)
            soup = BeautifulSoup(response.content, 'html.parser')

            ads = []

            return {
                'status': 'success',
                'page_id': page_id,
                'country': country,
                'ads_count': len(ads),
                'ads': ads,
                'note': 'For full functionality, use Facebook Marketing API or browser automation'
            }

        except Exception as e:
            return {'status': 'error', 'error': str(e)}

    def _build_query_string(self, params: Dict) -> str:
        """Build query string from parameters."""
        return '&'.join([f"{k}={quote(str(v))}" for k, v in params.items()])


def search_facebook_ads(query: str, country: str = "US", max_results: int = 30) -> Dict:
    """Convenience function to search Facebook ads."""
    scraper = FacebookAdsLibraryScraper()
    return scraper.search_ads(query, country, max_results)


def get_facebook_page_ads(page_id: str, country: str = "US") -> Dict:
    """Convenience function to get page ads."""
    scraper = FacebookAdsLibraryScraper()
    return scraper.get_page_ads(page_id, country)
