# Media Tools Suite

Video downloader, metadata scraper, and image background remover — **no API keys required**.

## Web App

Run the web interface:

```bash
pip install -r requirements.txt
python app.py
```

Then open **http://127.0.0.1:5000** in your browser. The web app provides:

- **Video Download** — Paste a URL, download from YouTube, Facebook, Instagram, TikTok
- **Metadata Scraper** — Fetch title, tags, channel, likes, comments without downloading
- **Background Remover** — Upload an image, remove the background with AI

---

## Download Engines

### Python (`video_downloader.py`)

| Platform   | Library                     | Install                          |
|-----------|-----------------------------|----------------------------------|
| **YouTube**   | [pytube](https://pypi.org/project/pytube/) | `pip install pytube`             |
| **Facebook**  | facebook-video-downloader (optional) or **yt-dlp** fallback | `pip install yt-dlp` (used if FB package not installed) |
| **TikTok**    | [TikTokApi](https://pypi.org/project/TikTokApi/) | `pip install TikTokApi` + `python -m playwright install` |
| **Instagram** | [instaloader](https://pypi.org/project/instaloader/) | `pip install instaloader`       |

Facebook: if `facebook-video-downloader` is not available on PyPI, the script falls back to **yt-dlp** for Facebook URLs.

### Node.js (`video_downloader_node.js`)

| Platform   | Library | Install |
|-----------|---------|---------|
| **YouTube**   | [ytdl-core](https://www.npmjs.com/package/ytdl-core) | `npm install ytdl-core` |
| **TikTok**    | [tiktok-scraper](https://www.npmjs.com/package/tiktok-scraper) | `npm install tiktok-scraper` |
| **Facebook**  | fb-video-downloader (optional) | Or use Python downloader |
| **Instagram** | instagram-scraper (optional) | Or use Python downloader |

```bash
npm install
node video_downloader_node.js "https://www.youtube.com/watch?v=VIDEO_ID" -o downloads
```

---

## CLI Tools

| Tool | Description |
|------|-------------|
| `video_downloader.py` | Download videos from YouTube, Facebook, Instagram, TikTok |
| `metadata_scraper.py` | Scrape video metadata (title, tags, channel, likes, comments, etc.) |
| `background_remover.py` | Remove image backgrounds with AI |

---

## Requirements

- **Python 3.9+** (for TikTokApi, instaloader)
- **Node.js** (optional) — for Node.js downloader script
- **Playwright** (for TikTokApi): `python -m playwright install` after `pip install TikTokApi`

### Optional

- [FFmpeg](https://ffmpeg.org/download.html) — for audio extraction (YouTube)
- [Node.js](https://nodejs.org/) — for `video_downloader_node.js`

---

## Installation

```bash
pip install -r requirements.txt
```

---

## 1. Video Downloader

Downloads from **YouTube**, **Facebook**, **Instagram**, **TikTok**.

### Fixing 403 Forbidden

If you get `HTTP 403 Forbidden` on YouTube:

1. Update yt-dlp: `pip install -U yt-dlp`
2. Install Node.js (helps with YouTube extraction)
3. Use browser cookies: `--cookies-from-browser chrome`
4. Or export cookies: `yt-dlp --cookies-from-browser chrome -o cookies.txt` then use `--cookies cookies.txt`

### Usage (Python)

```bash
# YouTube
python video_downloader.py "https://www.youtube.com/watch?v=VIDEO_ID"

# Facebook
python video_downloader.py "https://www.facebook.com/watch/?v=VIDEO_ID"

# TikTok
python video_downloader.py "https://www.tiktok.com/@user/video/123" -o my_videos

# Instagram (post or reel)
python video_downloader.py "https://www.instagram.com/p/SHORTCODE/"
python video_downloader.py "https://www.instagram.com/reel/SHORTCODE/"

# Audio only (YouTube only)
python video_downloader.py "url" --audio-only
```

### Usage (Node.js)

```bash
npm install
node video_downloader_node.js "https://www.youtube.com/watch?v=VIDEO_ID"
node video_downloader_node.js "https://www.tiktok.com/@user/video/123" -o downloads
```

---

## 2. Metadata Scraper

Extract video metadata without downloading.

### Fields (platform-dependent)

- **YouTube, Facebook, Instagram, TikTok**: title, description, tags, keywords
- **YouTube**: channel, channel URL, subscribers, likes, dislikes*, comments, views
- **Others**: uploader, views, likes, comments, duration, etc.

*YouTube no longer exposes dislike counts publicly.

### Usage

```bash
# Text output
python metadata_scraper.py "https://www.youtube.com/watch?v=VIDEO_ID"

# JSON output
python metadata_scraper.py "url" --json

# Multiple URLs
python metadata_scraper.py "url1" "url2" "url3"
```

---

## 3. Background Remover

Remove backgrounds from images using AI (rembg).

### Usage

```bash
# Single image (output: image_nobg.png)
python background_remover.py photo.jpg

# Custom output
python background_remover.py photo.jpg -o output.png

# Batch process folder
python background_remover.py ./images --batch -o ./output

# Different model (faster, less accurate)
python background_remover.py photo.jpg -m u2netp
```

### Models

- `u2net` (default) — best quality
- `u2netp` — faster, smaller
- `u2net_human_seg` — optimized for people
- `silueta` — silhouette-style
