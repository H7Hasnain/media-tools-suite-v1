"""
Facebook Scraper - Extract data from Facebook posts/videos using yt-dlp.
"""
import yt_dlp
from scrapers.stealth import get_ydl_opts


def scrape_facebook_post(url: str) -> dict:
    """Scrape Facebook post/video metadata."""
    ydl_opts = get_ydl_opts({"extract_flat": False})

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)

            return {
                'status': 'success',
                'id': info.get('id'),
                'title': info.get('title'),
                'description': info.get('description'),
                'uploader': info.get('uploader'),
                'uploader_url': info.get('uploader_url'),
                'duration': info.get('duration'),
                'view_count': info.get('view_count'),
                'like_count': info.get('like_count'),
                'thumbnail': info.get('thumbnail'),
                'media_url': info.get('url'),
                'timestamp': info.get('timestamp')
            }
    except Exception as e:
        return {'status': 'error', 'error': str(e)}


def scrape_facebook_video(url: str) -> dict:
    return scrape_facebook_post(url)


def scrape_facebook_page(page_url: str) -> dict:
    """Scrape a Facebook page's public videos/posts."""
    if not page_url.startswith("http"):
        page_url = f"https://www.facebook.com/{page_url}"
    try:
        ydl_opts = get_ydl_opts({"extract_flat": True})
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(page_url, download=False)
            entries = info.get('entries', []) if info else []
            results = []
            for entry in (entries or [])[:25]:
                results.append({
                    'id': entry.get('id'),
                    'title': entry.get('title'),
                    'url': entry.get('url') or entry.get('webpage_url'),
                    'uploader': entry.get('uploader'),
                    'duration': entry.get('duration'),
                })
            return {
                'status': 'success',
                'page_url': page_url,
                'results_count': len(results),
                'results': results,
            }
    except Exception as e:
        return {
            'status': 'partial',
            'page_url': page_url,
            'note': 'Facebook page scraping may require authentication for full results.',
            'error': str(e),
        }
