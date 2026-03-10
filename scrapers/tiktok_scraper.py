"""
TikTok Scraper - Extract data from TikTok videos using yt-dlp for robustness.
"""
import yt_dlp
from scrapers.stealth import get_ydl_opts


def scrape_tiktok_video(url: str) -> dict:
    """
    Scrape TikTok video metadata using yt-dlp.
    """
    ydl_opts = get_ydl_opts({"extract_flat": False})

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)

            return {
                'status': 'success',
                'platform': 'tiktok',
                'video_id': info.get('id'),
                'description': info.get('description') or info.get('title'),
                'author': {
                    'username': info.get('uploader_id'),
                    'nickname': info.get('uploader'),
                    'url': info.get('uploader_url')
                },
                'statistics': {
                    'views': info.get('view_count'),
                    'likes': info.get('like_count'),
                    'comments': info.get('comment_count'),
                    'shares': info.get('repost_count')
                },
                'music': {
                    'title': info.get('track'),
                    'artist': info.get('artist')
                },
                'download_url': info.get('url'),
                'timestamp': info.get('timestamp')
            }
    except Exception as e:
        return {'status': 'error', 'error': str(e)}


def scrape_tiktok_user(username: str) -> dict:
    """Scrape user info (limited via yt-dlp playlist logic or just link)."""
    url = f"https://www.tiktok.com/@{username}"
    return scrape_tiktok_video(url)


def scrape_tiktok_hashtag(tag: str) -> dict:
    url = f"https://www.tiktok.com/tag/{tag}"
    return scrape_tiktok_video(url)
