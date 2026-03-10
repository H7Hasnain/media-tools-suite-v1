"""
Instagram Scraper - Extract data from Instagram posts using yt-dlp.
"""
import yt_dlp
from scrapers.stealth import get_ydl_opts


def scrape_instagram_post(url: str) -> dict:
    """
    Scrape Instagram post metadata including caption, author, and media URL.
    """
    ydl_opts = get_ydl_opts({"extract_flat": True})

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)

            return {
                'status': 'success',
                'platform': 'instagram',
                'id': info.get('id'),
                'description': info.get('description') or info.get('title'),
                'author': {
                    'username': info.get('uploader_id'),
                    'name': info.get('uploader'),
                    'url': info.get('uploader_url')
                },
                'stats': {
                    'likes': info.get('like_count'),
                    'comments': info.get('comment_count')
                },
                'timestamp': info.get('timestamp'),
                'media_url': info.get('url'),
                'is_video': info.get('vcodec') != 'none'
            }
    except Exception as e:
        return {'status': 'error', 'error': str(e)}


def scrape_instagram_profile(username: str) -> dict:
    if not username.startswith("http"):
        username = f"https://www.instagram.com/{username}/"
    return scrape_instagram_post(username)


def scrape_instagram_hashtag(tag: str) -> dict:
    """Scrape Instagram hashtag page."""
    tag = tag.lstrip("#")
    url = f"https://www.instagram.com/explore/tags/{tag}/"
    try:
        ydl_opts = get_ydl_opts({"extract_flat": True})
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            entries = info.get('entries', []) if info else []
            results = []
            for entry in (entries or [])[:25]:
                results.append({
                    'id': entry.get('id'),
                    'title': entry.get('title'),
                    'url': entry.get('url') or entry.get('webpage_url'),
                    'uploader': entry.get('uploader'),
                })
            return {
                'status': 'success',
                'hashtag': tag,
                'results_count': len(results),
                'results': results,
            }
    except Exception as e:
        return {
            'status': 'partial',
            'hashtag': tag,
            'note': 'Instagram hashtag scraping requires authentication for full results.',
            'error': str(e),
        }
