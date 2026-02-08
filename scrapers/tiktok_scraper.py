"""
TikTok Scraper - Extract data from TikTok videos using yt-dlp for robustness.
"""
import yt_dlp
import sys

def scrape_tiktok_video(url: str) -> dict:
    """
    Scrape TikTok video metadata using yt-dlp.
    """
    ydl_opts = {
        'quiet': True,
        'no_warnings': True,
        'skip_download': True,
        'extract_flat': False,
        'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    }
    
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
                'download_url': info.get('url'), # Direct video URL
                'timestamp': info.get('timestamp')
            }
    except Exception as e:
        return {'status': 'error', 'error': str(e)}

def scrape_tiktok_user(username: str) -> dict:
    """Scrape user info (limited via yt-dlp playlist logic or just link)."""
    # yt-dlp supports user profiles as playlists
    url = f"https://www.tiktok.com/@{username}"
    return scrape_tiktok_video(url) # Re-use generic checker

def scrape_tiktok_hashtag(tag: str) -> dict:
    url = f"https://www.tiktok.com/tag/{tag}"
    return scrape_tiktok_video(url)
