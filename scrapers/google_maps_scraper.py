"""
Google Maps / Local Search Scraper (Basic)
Uses Google Local Search (tbm=lcl) to find businesses.
Note: This is a best-effort scraper as Google structures change frequently.
"""
from bs4 import BeautifulSoup
import urllib.parse
import sys
from scrapers.stealth import stealth_get


def scrape_google_maps(query: str, location: str = "") -> dict:
    """
    Search for businesses/places on Google Maps (Local Search).
    """
    full_query = f"{query} {location}".strip()

    url = f"https://www.google.com/search?tbm=lcl&q={urllib.parse.quote(full_query)}"

    try:
        response = stealth_get(url, timeout=10)
        if response.status_code != 200:
            return {'status': 'error', 'error': f'Google returned HTTP {response.status_code}'}

        soup = BeautifulSoup(response.text, 'html.parser')

        results = []

        items = soup.find_all('div', class_='rllt__details')

        for item in items:
            try:
                title_div = item.find('div', class_='dbg0pd') or item.find('div', role='heading')
                title = title_div.get_text(strip=True) if title_div else "Unknown"

                rating_div = item.find('span', class_='BTtC6e')
                rating = rating_div.get_text(strip=True) if rating_div else None

                details_div = item.find_all('div')
                details_text = [d.get_text(strip=True) for d in details_div[1:] if d.get_text(strip=True)]

                phone = None
                for t in details_text:
                    if set(t) & set('0123456789') and len(t) > 7:
                         phone = t

                website = None
                links = item.parent.find_all('a')
                for l in links:
                    href = l.get('href', '')
                    if 'url?q=' in href and 'google.com' not in href:
                         parsed = urllib.parse.parse_qs(urllib.parse.urlparse(href).query)
                         if 'q' in parsed:
                             website = parsed['q'][0]
                             break

                results.append({
                    'title': title,
                    'rating': rating,
                    'phone_or_address': ", ".join(details_text[:2]),
                    'website': website
                })
            except:
                 continue

        if not results:
            return {
                'status': 'success',
                'query': full_query,
                'results_count': 0,
                'note': "No direct local results found via this method. Try a broader location.",
                'places': []
            }

        return {
            'status': 'success',
            'query': full_query,
            'results_count': len(results),
            'places': results
        }

    except Exception as e:
        return {'status': 'error', 'error': str(e)}


search_google_maps = scrape_google_maps
