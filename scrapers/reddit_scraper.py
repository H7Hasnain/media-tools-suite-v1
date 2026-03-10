"""
Reddit Scraper - Extract posts, comments, and subreddit data.
"""
import json
from typing import Dict, List
from bs4 import BeautifulSoup
from scrapers.stealth import create_session


class RedditScraper:
    def __init__(self):
        self.base_url = "https://www.reddit.com"
        self.session = create_session()
        self.session.headers.update({
            "Accept": "application/json",
        })

    def scrape_subreddit(self, subreddit: str, sort: str = "hot", max_posts: int = 25) -> Dict:
        """
        Scrape posts from a subreddit.
        If 'subreddit' contains spaces, it's treated as a search query.
        """
        subreddit = subreddit.strip()

        if " " in subreddit:
            return self.search_reddit(subreddit, max_posts)

        if subreddit.lower().startswith("r/"):
            subreddit = subreddit[2:]

        try:
            url = f"{self.base_url}/r/{subreddit}/{sort}.json?limit={max_posts}&raw_json=1"
            response = self.session.get(url, timeout=10)

            if response.status_code == 200:
                data = response.json()
                posts = []

                children = data.get('data', {}).get('children', [])
                if not children:
                     return self.search_reddit(subreddit, max_posts)

                for post in children:
                    post_data = post.get('data', {})
                    posts.append({
                        'id': post_data.get('id', ''),
                        'title': post_data.get('title', ''),
                        'author': post_data.get('author', ''),
                        'score': post_data.get('score', 0),
                        'num_comments': post_data.get('num_comments', 0),
                        'created_utc': post_data.get('created_utc', 0),
                        'url': post_data.get('url', ''),
                        'permalink': f"{self.base_url}{post_data.get('permalink', '')}",
                        'selftext': post_data.get('selftext', ''),
                        'is_video': post_data.get('is_video', False),
                        'thumbnail': post_data.get('thumbnail', ''),
                        'upvote_ratio': post_data.get('upvote_ratio', 0),
                    })

                return {
                    'status': 'success',
                    'subreddit': subreddit,
                    'sort': sort,
                    'posts_count': len(posts),
                    'posts': posts,
                }
            elif response.status_code == 404:
                return self.search_reddit(subreddit, max_posts)
            elif response.status_code == 403:
                return {'status': 'error', 'error': 'Reddit is blocking requests from this server. This is a known limitation with cloud-hosted environments. Try using a proxy or the official Reddit API.'}

            return {'status': 'error', 'error': f'HTTP {response.status_code}'}

        except Exception as e:
            return {'status': 'error', 'error': str(e)}

    def scrape_post(self, post_url: str) -> Dict:
        """
        Scrape a specific Reddit post and its comments.
        """
        try:
            json_url = post_url.rstrip('/') + '.json?raw_json=1'
            response = self.session.get(json_url, timeout=10)

            if response.status_code == 200:
                data = response.json()

                post_data = data[0]['data']['children'][0]['data']

                comments = []
                if len(data) > 1:
                    comments_data = data[1]['data']['children']
                    for comment in comments_data:
                        if comment.get('kind') == 't1':
                            comment_data = comment.get('data', {})
                            comments.append({
                                'id': comment_data.get('id', ''),
                                'author': comment_data.get('author', ''),
                                'body': comment_data.get('body', ''),
                                'score': comment_data.get('score', 0),
                                'created_utc': comment_data.get('created_utc', 0),
                            })

                return {
                    'status': 'success',
                    'post': {
                        'id': post_data.get('id', ''),
                        'title': post_data.get('title', ''),
                        'author': post_data.get('author', ''),
                        'score': post_data.get('score', 0),
                        'num_comments': post_data.get('num_comments', 0),
                        'selftext': post_data.get('selftext', ''),
                        'url': post_data.get('url', ''),
                        'created_utc': post_data.get('created_utc', 0),
                    },
                    'comments_count': len(comments),
                    'comments': comments,
                }

            return {'status': 'error', 'error': f'HTTP {response.status_code}'}

        except Exception as e:
            return {'status': 'error', 'error': str(e)}

    def scrape_user(self, username: str, max_posts: int = 25) -> Dict:
        """
        Scrape a Reddit user's posts.
        """
        try:
            url = f"{self.base_url}/user/{username}.json?limit={max_posts}&raw_json=1"
            response = self.session.get(url, timeout=10)

            if response.status_code == 200:
                data = response.json()
                posts = []

                for post in data.get('data', {}).get('children', []):
                    post_data = post.get('data', {})
                    posts.append({
                        'id': post_data.get('id', ''),
                        'title': post_data.get('title', ''),
                        'subreddit': post_data.get('subreddit', ''),
                        'score': post_data.get('score', 0),
                        'num_comments': post_data.get('num_comments', 0),
                        'created_utc': post_data.get('created_utc', 0),
                        'permalink': f"{self.base_url}{post_data.get('permalink', '')}",
                    })

                return {
                    'status': 'success',
                    'username': username,
                    'posts_count': len(posts),
                    'posts': posts,
                }

            return {'status': 'error', 'error': f'HTTP {response.status_code}'}

        except Exception as e:
            return {'status': 'error', 'error': str(e)}

    def search_reddit(self, query: str, max_results: int = 25) -> Dict:
        """
        Search Reddit for posts.
        """
        try:
            from urllib.parse import quote
            url = f"{self.base_url}/search.json?q={quote(query)}&limit={max_results}&raw_json=1"
            response = self.session.get(url, timeout=10)

            if response.status_code == 200:
                data = response.json()
                posts = []

                for post in data.get('data', {}).get('children', []):
                    post_data = post.get('data', {})
                    posts.append({
                        'id': post_data.get('id', ''),
                        'title': post_data.get('title', ''),
                        'subreddit': post_data.get('subreddit', ''),
                        'author': post_data.get('author', ''),
                        'score': post_data.get('score', 0),
                        'num_comments': post_data.get('num_comments', 0),
                        'permalink': f"{self.base_url}{post_data.get('permalink', '')}",
                    })

                return {
                    'status': 'success',
                    'query': query,
                    'results_count': len(posts),
                    'posts': posts,
                }

            return {'status': 'error', 'error': f'HTTP {response.status_code}'}

        except Exception as e:
            return {'status': 'error', 'error': str(e)}


def scrape_reddit_subreddit(subreddit: str, sort: str = "hot", max_posts: int = 25) -> Dict:
    """Convenience function to scrape subreddit."""
    scraper = RedditScraper()
    return scraper.scrape_subreddit(subreddit, sort, max_posts)


def scrape_reddit_post(post_url: str) -> Dict:
    """Convenience function to scrape Reddit post."""
    scraper = RedditScraper()
    return scraper.scrape_post(post_url)


def scrape_reddit_user(username: str, max_posts: int = 25) -> Dict:
    """Convenience function to scrape Reddit user."""
    scraper = RedditScraper()
    return scraper.scrape_user(username, max_posts)


def search_reddit(query: str, max_results: int = 25) -> Dict:
    """Convenience function to search Reddit."""
    scraper = RedditScraper()
    return scraper.search_reddit(query, max_results)
