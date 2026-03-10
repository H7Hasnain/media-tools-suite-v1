# Media Tools Suite

## Overview
Flask-based media utility and scraping suite. Serves both API endpoints and a frontend UI for video downloading, web/social media scraping, metadata extraction, background removal, media compression, and AI dubbing.

## Architecture
- **Backend**: Python/Flask (`app.py`) on port 5000
- **Frontend**: Static HTML/CSS/JS in `static/`
- **Scrapers**: Modular scraper modules in `scrapers/` package
- **Stealth Layer**: `scrapers/stealth.py` provides rotating user agents, stealth headers, and resilient HTTP sessions for anti-bot evasion

## Key Files
- `app.py` — Main Flask application with all API routes
- `auth.py` — Authentication (JWT-based sessions, API keys)
- `scrapers/stealth.py` — Shared anti-detection utilities (rotating UAs, stealth headers, session creation, SSL fallback)
- `scrapers/` — Individual scraper modules (tiktok, instagram, facebook, twitter, reddit, google_maps, linkedin, ecommerce, email_verifier, facebook_ads, website_crawler)
- `static/index.html` — Main frontend
- `static/api_docs.html` — Interactive API documentation
- `video_downloader.py` — Video download engine
- `metadata_scraper.py` — Video metadata extraction
- `background_remover.py` — AI background removal
- `media_compressor.py` — Media compression
- `dubbing_engine.py` — AI dubbing engine

## API Sections
1. **Media Downloads** — `/api/download`
2. **Web Scraping** — `/api/scraper/website`, `/api/scrape-js`, `/api/metadata`
3. **Social Media** — `/api/scraper/tiktok`, `/api/scraper/instagram`, `/api/scraper/facebook`, `/api/scraper/twitter`, `/api/scraper/reddit`
4. **Business/Lead** — `/api/scraper/google-maps`, `/api/scraper/linkedin`, `/api/scraper/ecommerce`, `/api/scraper/facebook-ads`
5. **Utilities** — `/api/scraper/email-verifier`, `/api/compress`, `/api/remove-bg`

## Anti-Bot / Privacy
- `robots.txt` blocks crawlers from `/api/`, `/downloads/`, `/uploads/`
- `X-Robots-Tag: noindex, nofollow, noarchive, nosnippet` on all API responses
- Rotating modern user agents across all scraper modules
- Stealth HTTP headers (Sec-Fetch-*, DNT, etc.)
- SSL verification with automatic fallback

## Known Limitations
- Reddit blocks requests from cloud/datacenter IPs (returns 403)
- Facebook Ads Library scraper returns minimal data (requires JS rendering)
- LinkedIn scraper limited to public profile data without authentication

## Dependencies
Python packages in `requirements.txt`: Flask, flask-cors, requests, yt-dlp, pytubefix, beautifulsoup4, lxml, html2text, Pillow, pydub, deep-translator, edge-tts, PyJWT, dnspython
