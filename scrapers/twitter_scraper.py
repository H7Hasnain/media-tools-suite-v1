"""
Twitter/X Scraper - Extract data from Tweets using yt-dlp.
"""
import yt_dlp

def scrape_tweet(url: str) -> dict:
    """Scrape Tweet data."""
    # Ensure x.com is handled
    url = url.replace("x.com", "twitter.com")
    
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

def scrape_twitter_user(username: str) -> dict:
    # yt-dlp supports user timelines too
    url = f"https://twitter.com/{username}"
    return scrape_tweet(url)
