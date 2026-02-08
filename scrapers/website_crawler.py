"""
Website Content Crawler - Extract text content from websites in Markdown format.
Supports rich formatting, HTML cleaning, and integration with LLM applications.
"""
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
import html2text
import re
from typing import Dict, List, Optional

class WebsiteCrawler:
    def __init__(self):
        self.h = html2text.HTML2Text()
        self.h.ignore_links = False
        self.h.ignore_images = False
        self.h.body_width = 0  # Don't wrap text
        
    def crawl(self, url: str, max_depth: int = 2, max_pages: int = 50) -> Dict:
        """
        Crawl a website and extract content in Markdown format.
        
        Args:
            url: Starting URL to crawl
            max_depth: Maximum depth to crawl (default: 2)
            max_pages: Maximum number of pages to crawl (default: 50)
            
        Returns:
            Dictionary with crawled data
        """
        try:
            visited = set()
            to_visit = [(url, 0)]
            results = []
            
            while to_visit and len(results) < max_pages:
                current_url, depth = to_visit.pop(0)
                
                if current_url in visited or depth > max_depth:
                    continue
                    
                visited.add(current_url)
                
                try:
                    response = requests.get(current_url, timeout=10, headers={
                        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
                    })
                    response.raise_for_status()
                    
                    soup = BeautifulSoup(response.content, 'html.parser')
                    
                    # Remove script and style elements
                    for script in soup(["script", "style", "nav", "footer", "header"]):
                        script.decompose()
                    
                    # Extract title
                    title = soup.find('title')
                    title_text = title.get_text().strip() if title else "No Title"
                    
                    # Convert to markdown
                    html_content = str(soup)
                    markdown_content = self.h.handle(html_content)
                    
                    # Clean up markdown
                    markdown_content = self._clean_markdown(markdown_content)
                    
                    results.append({
                        'url': current_url,
                        'title': title_text,
                        'content': markdown_content,
                        'depth': depth,
                        'word_count': len(markdown_content.split())
                    })
                    
                    # Find links for next level
                    if depth < max_depth:
                        for link in soup.find_all('a', href=True):
                            next_url = urljoin(current_url, link['href'])
                            if self._is_same_domain(url, next_url) and next_url not in visited:
                                to_visit.append((next_url, depth + 1))
                                
                except Exception as e:
                    print(f"Error crawling {current_url}: {str(e)}")
                    continue
            
            return {
                'status': 'success',
                'pages_crawled': len(results),
                'total_words': sum(r['word_count'] for r in results),
                'results': results
            }
            
        except Exception as e:
            return {
                'status': 'error',
                'error': str(e)
            }
    
    def _clean_markdown(self, markdown: str) -> str:
        """Clean up markdown content."""
        # Remove excessive newlines
        markdown = re.sub(r'\n{3,}', '\n\n', markdown)
        # Remove empty links
        markdown = re.sub(r'\[\]\([^)]*\)', '', markdown)
        return markdown.strip()
    
    def _is_same_domain(self, base_url: str, check_url: str) -> bool:
        """Check if two URLs are from the same domain."""
        return urlparse(base_url).netloc == urlparse(check_url).netloc

def crawl_website(url: str, max_depth: int = 2, max_pages: int = 50) -> Dict:
    """Convenience function to crawl a website."""
    crawler = WebsiteCrawler()
    return crawler.crawl(url, max_depth, max_pages)
