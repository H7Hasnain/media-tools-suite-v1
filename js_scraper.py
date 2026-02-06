#!/usr/bin/env python3
"""
JS Protected Website Scraper
Uses Playwright to render JavaScript and bypass simple bot detections.
"""

import asyncio
import sys
from bs4 import BeautifulSoup


async def scrape_js_content(url: str, wait_until: str = "networkidle", timeout: int = 30000) -> dict:
    """
    Scrape a website using Playwright.
    Returns a dict with title, content, and metadata.
    """
    try:
        from playwright.async_api import async_playwright
    except ImportError:
        return {
            "url": url,
            "title": "Error",
            "content": "Playwright is not installed. Web scraping requires 'playwright' package.",
            "html": "",
            "status": "error",
            "error": "Playwright not installed"
        }

    result = {
        "url": url,
        "title": "",
        "content": "",
        "html": "",
        "status": "error",
        "error": None
    }

    try:
        async with async_playwright() as p:
            # Use chromium for stability
            browser = await p.chromium.launch(headless=True)
            
            # Use a realistic context
            context = await browser.new_context(
                user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                viewport={"width": 1280, "height": 720}
            )
            
            page = await context.new_page()
            
            # Go to URL
            print(f"Navigating to {url}...")
            response = await page.goto(url, wait_until=wait_until, timeout=timeout)
            
            if not response:
                raise Exception("No response from server")
            
            # Get basic info
            result["title"] = await page.title()
            result["html"] = await page.content()
            
            # Process with BeautifulSoup to get clean text
            soup = BeautifulSoup(result["html"], "html.parser")
            
            # Remove scripts and styles
            for script in soup(["script", "style"]):
                script.extract()
            
            # Get text
            text = soup.get_text(separator="\n")
            # Clean up whitespace
            lines = (line.strip() for line in text.splitlines())
            chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
            result["content"] = "\n".join(chunk for chunk in chunks if chunk)
            
            result["status"] = "success"
            await browser.close()
            
    except Exception as e:
        print(f"[ERROR] Scraper failed: {e}")
        result["status"] = "failed"
        result["error"] = str(e)
        
    return result


def scrape_site_sync(url: str, wait_until: str = "networkidle") -> dict:
    """Synchronous wrapper for async scraper."""
    return asyncio.run(scrape_js_content(url, wait_until=wait_until))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python js_scraper.py <url>")
        sys.exit(1)
        
    target_url = sys.argv[1]
    res = scrape_site_sync(target_url)
    
    import json
    if res["status"] == "success":
        # Print first 500 chars of content for preview
        print(f"Title: {res['title']}")
        print(f"Content Preview:\n{res['content'][:500]}...")
    else:
        print(f"Failed: {res['error']}")
