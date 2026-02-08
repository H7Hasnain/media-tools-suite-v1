"""
LinkedIn Scraper - Extract profile data including email and contact information.
"""
import requests
import json
import re
from typing import Dict
from bs4 import BeautifulSoup

class LinkedInScraper:
    def __init__(self):
        self.base_url = "https://www.linkedin.com"
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        }
    
    def scrape_profile(self, profile_url: str) -> Dict:
        """
        Scrape LinkedIn profile data.
        
        Args:
            profile_url: LinkedIn profile URL
            
        Returns:
            Dictionary with profile data
        """
        try:
            # Note: LinkedIn requires authentication for most data
            # This is a simplified version that extracts public data
            
            response = requests.get(profile_url, headers=self.headers, timeout=10)
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Extract name from title or meta tags
            title_tag = soup.find('title')
            name = title_tag.get_text().split('|')[0].strip() if title_tag else ''
            
            # Extract from meta tags
            og_title = soup.find('meta', property='og:title')
            og_description = soup.find('meta', property='og:description')
            og_image = soup.find('meta', property='og:image')
            
            profile_data = {
                'name': og_title['content'] if og_title else name,
                'description': og_description['content'] if og_description else '',
                'image': og_image['content'] if og_image else '',
                'url': profile_url,
            }
            
            # Try to extract structured data
            scripts = soup.find_all('script', type='application/ld+json')
            for script in scripts:
                try:
                    data = json.loads(script.string)
                    if isinstance(data, dict) and data.get('@type') == 'Person':
                        profile_data.update({
                            'name': data.get('name', profile_data['name']),
                            'job_title': data.get('jobTitle', ''),
                            'company': data.get('worksFor', {}).get('name', ''),
                        })
                except:
                    continue
            
            return {
                'status': 'success',
                'profile': profile_data,
                'note': 'Limited data available without authentication. For full access, use LinkedIn API or authenticated scraping.'
            }
            
        except Exception as e:
            return {'status': 'error', 'error': str(e)}
    
    def extract_email(self, profile_data: Dict) -> Dict:
        """
        Attempt to extract or predict email from profile data.
        
        Args:
            profile_data: Profile data dictionary
            
        Returns:
            Dictionary with email predictions
        """
        try:
            name = profile_data.get('name', '')
            company = profile_data.get('company', '')
            
            if not name or not company:
                return {
                    'status': 'error',
                    'error': 'Insufficient data to predict email'
                }
            
            # Generate email predictions
            first_name = name.split()[0].lower() if name else ''
            last_name = name.split()[-1].lower() if len(name.split()) > 1 else ''
            company_domain = self._get_company_domain(company)
            
            predictions = []
            if company_domain:
                patterns = [
                    f"{first_name}.{last_name}@{company_domain}",
                    f"{first_name}{last_name}@{company_domain}",
                    f"{first_name[0]}{last_name}@{company_domain}",
                    f"{first_name}@{company_domain}",
                    f"{last_name}@{company_domain}",
                ]
                predictions = [p for p in patterns if first_name and last_name]
            
            return {
                'status': 'success',
                'predictions': predictions,
                'note': 'These are predicted emails. Verify before use.'
            }
            
        except Exception as e:
            return {'status': 'error', 'error': str(e)}
    
    def _get_company_domain(self, company_name: str) -> str:
        """Attempt to get company domain from name."""
        # Simple heuristic - in production, use a company domain database
        company_clean = re.sub(r'[^a-z0-9]', '', company_name.lower())
        
        # Common company domain mappings
        domain_map = {
            'google': 'google.com',
            'microsoft': 'microsoft.com',
            'amazon': 'amazon.com',
            'facebook': 'facebook.com',
            'meta': 'fb.com',
            'apple': 'apple.com',
            'netflix': 'netflix.com',
            'tesla': 'tesla.com',
        }
        
        for key, domain in domain_map.items():
            if key in company_clean:
                return domain
        
        # Default: company name + .com
        return f"{company_clean}.com"

def scrape_linkedin_profile(profile_url: str) -> Dict:
    """Convenience function to scrape LinkedIn profile."""
    scraper = LinkedInScraper()
    return scraper.scrape_profile(profile_url)

def extract_linkedin_email(profile_data: Dict) -> Dict:
    """Convenience function to extract email from profile."""
    scraper = LinkedInScraper()
    return scraper.extract_email(profile_data)
