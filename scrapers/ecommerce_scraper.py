"""
E-commerce Scraper - Extract product data from e-commerce websites.
"""
import requests
import json
import re
from typing import Dict, List
from bs4 import BeautifulSoup
from urllib.parse import urlparse

class EcommerceScraper:
    def __init__(self):
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        }
    
    def scrape_product(self, product_url: str) -> Dict:
        """
        Scrape product data from e-commerce website.
        
        Args:
            product_url: Product page URL
            
        Returns:
            Dictionary with product data
        """
        try:
            response = requests.get(product_url, headers=self.headers, timeout=10)
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Detect platform
            domain = urlparse(product_url).netloc
            
            if 'amazon' in domain:
                return self._scrape_amazon(soup, product_url)
            elif 'ebay' in domain:
                return self._scrape_ebay(soup, product_url)
            elif 'shopify' in domain or self._is_shopify(soup):
                return self._scrape_shopify(soup, product_url)
            else:
                return self._scrape_generic(soup, product_url)
            
        except Exception as e:
            return {'status': 'error', 'error': str(e)}
    
    def _scrape_amazon(self, soup: BeautifulSoup, url: str) -> Dict:
        """Scrape Amazon product."""
        try:
            # Extract product data from Amazon
            title_elem = soup.find('span', id='productTitle')
            price_elem = soup.find('span', class_='a-price-whole')
            rating_elem = soup.find('span', class_='a-icon-alt')
            image_elem = soup.find('img', id='landingImage')
            
            # Extract from JSON-LD
            product_data = self._extract_json_ld(soup)
            
            return {
                'status': 'success',
                'platform': 'Amazon',
                'url': url,
                'title': title_elem.get_text().strip() if title_elem else product_data.get('name', ''),
                'price': price_elem.get_text().strip() if price_elem else product_data.get('offers', {}).get('price', ''),
                'currency': product_data.get('offers', {}).get('priceCurrency', 'USD'),
                'rating': rating_elem.get_text().split()[0] if rating_elem else product_data.get('aggregateRating', {}).get('ratingValue', ''),
                'image': image_elem.get('src') if image_elem else product_data.get('image', ''),
                'availability': product_data.get('offers', {}).get('availability', ''),
            }
            
        except Exception as e:
            return {'status': 'error', 'error': str(e), 'platform': 'Amazon'}
    
    def _scrape_ebay(self, soup: BeautifulSoup, url: str) -> Dict:
        """Scrape eBay product."""
        try:
            product_data = self._extract_json_ld(soup)
            
            title_elem = soup.find('h1', class_='x-item-title__mainTitle')
            price_elem = soup.find('div', class_='x-price-primary')
            
            return {
                'status': 'success',
                'platform': 'eBay',
                'url': url,
                'title': title_elem.get_text().strip() if title_elem else product_data.get('name', ''),
                'price': price_elem.get_text().strip() if price_elem else product_data.get('offers', {}).get('price', ''),
                'currency': product_data.get('offers', {}).get('priceCurrency', 'USD'),
                'image': product_data.get('image', ''),
            }
            
        except Exception as e:
            return {'status': 'error', 'error': str(e), 'platform': 'eBay'}
    
    def _scrape_shopify(self, soup: BeautifulSoup, url: str) -> Dict:
        """Scrape Shopify store product."""
        try:
            # Shopify stores often have product JSON
            product_json_elem = soup.find('script', type='application/ld+json')
            
            if product_json_elem:
                product_data = json.loads(product_json_elem.string)
                
                if isinstance(product_data, list):
                    product_data = next((p for p in product_data if p.get('@type') == 'Product'), {})
                
                return {
                    'status': 'success',
                    'platform': 'Shopify',
                    'url': url,
                    'title': product_data.get('name', ''),
                    'price': product_data.get('offers', {}).get('price', ''),
                    'currency': product_data.get('offers', {}).get('priceCurrency', 'USD'),
                    'image': product_data.get('image', ''),
                    'description': product_data.get('description', ''),
                }
            
            return self._scrape_generic(soup, url)
            
        except Exception as e:
            return {'status': 'error', 'error': str(e), 'platform': 'Shopify'}
    
    def _scrape_generic(self, soup: BeautifulSoup, url: str) -> Dict:
        """Generic e-commerce scraper."""
        try:
            # Try to extract from JSON-LD
            product_data = self._extract_json_ld(soup)
            
            if product_data:
                return {
                    'status': 'success',
                    'platform': 'Generic',
                    'url': url,
                    'title': product_data.get('name', ''),
                    'price': product_data.get('offers', {}).get('price', ''),
                    'currency': product_data.get('offers', {}).get('priceCurrency', ''),
                    'image': product_data.get('image', ''),
                    'description': product_data.get('description', ''),
                }
            
            # Fallback to meta tags
            og_title = soup.find('meta', property='og:title')
            og_price = soup.find('meta', property='og:price:amount')
            og_image = soup.find('meta', property='og:image')
            
            return {
                'status': 'success',
                'platform': 'Generic',
                'url': url,
                'title': og_title['content'] if og_title else '',
                'price': og_price['content'] if og_price else '',
                'image': og_image['content'] if og_image else '',
            }
            
        except Exception as e:
            return {'status': 'error', 'error': str(e)}
    
    def _extract_json_ld(self, soup: BeautifulSoup) -> Dict:
        """Extract product data from JSON-LD."""
        scripts = soup.find_all('script', type='application/ld+json')
        
        for script in scripts:
            try:
                data = json.loads(script.string)
                
                # Handle array of JSON-LD objects
                if isinstance(data, list):
                    for item in data:
                        if item.get('@type') == 'Product':
                            return item
                elif data.get('@type') == 'Product':
                    return data
                    
            except:
                continue
        
        return {}
    
    def _is_shopify(self, soup: BeautifulSoup) -> bool:
        """Check if site is powered by Shopify."""
        shopify_indicators = [
            soup.find('meta', attrs={'name': 'shopify-checkout-api-token'}),
            soup.find('script', src=re.compile(r'cdn\.shopify\.com')),
        ]
        return any(shopify_indicators)

def scrape_ecommerce_product(product_url: str) -> Dict:
    """Convenience function to scrape e-commerce product."""
    scraper = EcommerceScraper()
    return scraper.scrape_product(product_url)
