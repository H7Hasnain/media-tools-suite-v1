"""
Google Maps / Local Search Scraper (Basic)
Uses Google Local Search (tbm=lcl) to find businesses.
Note: This is a best-effort scraper as Google structures change frequently.
"""
import requests
from bs4 import BeautifulSoup
import urllib.parse
import sys

def scrape_google_maps(query: str, location: str = "") -> dict:
    """
    Search for businesses/places on Google Maps (Local Search).
    """
    full_query = f"{query} {location}".strip()
    
    # Use tbm=lcl for Local results
    url = f"https://www.google.com/search?tbm=lcl&q={urllib.parse.quote(full_query)}"
    
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
        'Accept-Language': 'en-US,en;q=0.9',
        'Cache-Control': 'max-age=0',
        'Connection': 'keep-alive',
    }
    
    try:
        response = requests.get(url, headers=headers, timeout=10)
        if response.status_code != 200:
            return {'status': 'error', 'error': f'Google returned HTTP {response.status_code}'}
            
        soup = BeautifulSoup(response.text, 'html.parser')
        
        results = []
        
        # Google Local results are often in divs with class "rllt__details"
        # Or "C8TUKc" (container)
        
        # Strategy 1: Look for common container classes
        # .rllt__details usually contains the text info
        items = soup.find_all('div', class_='rllt__details')
        
        for item in items:
            try:
                # Title often in class "OSrXXb" or just the first div
                title_div = item.find('div', class_='dbg0pd') or item.find('div', role='heading')
                title = title_div.get_text(strip=True) if title_div else "Unknown"
                
                # Rating is usually in a span like "4.5"
                rating_div = item.find('span', class_='BTtC6e') 
                rating = rating_div.get_text(strip=True) if rating_div else None
                
                # Address/Phone is in the text below
                # Extract all text and assume structure
                details_div = item.find_all('div')
                details_text = [d.get_text(strip=True) for d in details_div[1:] if d.get_text(strip=True)]
                
                # Attempt to parse phone
                phone = None
                for t in details_text:
                    if set(t) & set('0123456789') and len(t) > 7:
                         # Very basic phone check
                         phone = t
                
                # Link is in the parent usually (we are in details)
                # We need to find the parent <a> tag?
                # Actually rllt__details is inside a div, the link usually covers the whole block 
                # or is nearby.
                # In basic HTML, the title is usually not a link in LCL view, but there is a "Website" button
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
                    'phone_or_address': ", ".join(details_text[:2]), # Heuristic
                    'website': website
                })
            except:
                 continue
                 
        if not results:
            # Fallback for "zero results" logic or different layout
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
