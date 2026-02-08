"""
Facebook Scraper - Extract data from Facebook posts/videos using yt-dlp.
"""
import yt_dlp

def scrape_facebook_post(url: str) -> dict:
    """Scrape Facebook post/video metadata."""
    ydl_opts = {
        'quiet': True,
        'no_warnings': True,
        'skip_download': True,
        'user_agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
    }
    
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
                'media_url': info.get('url'), # Best quality URL
                'timestamp': info.get('timestamp')
            }
    except Exception as e:
        return {'status': 'error', 'error': str(e)}

def scrape_facebook_video(url: str) -> dict:
    return scrape_facebook_post(url)
