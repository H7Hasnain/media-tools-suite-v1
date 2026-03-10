"""
Twitter/X Scraper - Extract data from Tweets using yt-dlp.
"""
import yt_dlp
from scrapers.stealth import get_ydl_opts


def scrape_tweet(url: str) -> dict:
    """Scrape Tweet data."""
    url = url.replace("x.com", "twitter.com")

    ydl_opts = get_ydl_opts({"extract_flat": False})

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)

            return {
                'status': 'success',
                'id': info.get('id'),
                'text': info.get('description') or info.get('title'),
                'author': {
                    'username': info.get('uploader_id'),
                    'name': info.get('uploader'),
                    'url': info.get('uploader_url')
                },
                'stats': {
                    'likes': info.get('like_count'),
                    'retweets': info.get('repost_count'),
                    'comments': info.get('comment_count')
                },
                'media_url': info.get('url'),
                'thumbnail': info.get('thumbnail'),
                'timestamp': info.get('timestamp')
            }
    except Exception as e:
        return {'status': 'error', 'error': str(e)}


scrape_twitter_tweet = scrape_tweet


def scrape_twitter_user(username: str) -> dict:
    url = f"https://twitter.com/{username}"
    return scrape_tweet(url)


scrape_twitter_profile = scrape_twitter_user


def search_twitter(query: str) -> dict:
    """Search Twitter - limited via yt-dlp, returns profile/video results."""
    url = f"https://twitter.com/search?q={query}"
    try:
        ydl_opts = get_ydl_opts({"extract_flat": True})
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            entries = info.get('entries', []) if info else []
            results = []
            for entry in (entries or []):
                results.append({
                    'id': entry.get('id'),
                    'title': entry.get('title'),
                    'url': entry.get('url') or entry.get('webpage_url'),
                    'uploader': entry.get('uploader'),
                })
            return {
                'status': 'success',
                'query': query,
                'results_count': len(results),
                'results': results,
            }
    except Exception as e:
        return {
            'status': 'partial',
            'query': query,
            'note': 'Twitter search via yt-dlp has limited support. Provide a direct tweet or profile URL for best results.',
            'error': str(e),
        }
