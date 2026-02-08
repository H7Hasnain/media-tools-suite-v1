"""
Instagram Scraper - Extract data from Instagram posts using yt-dlp.
"""
import yt_dlp

def scrape_instagram_post(url: str) -> dict:
    """
    Scrape Instagram post metadata including caption, author, and media URL.
    """
    ydl_opts = {
        'quiet': True,
        'no_warnings': True,
        'skip_download': True,
        'extract_flat': True # For profiles might be faster
    }
    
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
    url = f"https://www.instagram.com/{username}/"
    return scrape_instagram_post(url)
