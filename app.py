#!/usr/bin/env python3
"""
Flask backend for Media Tools Suite.
Serves API and frontend for video download, metadata scraping, and background removal.
"""
# Set before any Hugging Face usage: faster cache on Windows, suppress symlink warning
import os
if os.name == "nt":
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS", "1")
# Optional: set HF_TOKEN in env for higher rate limits and faster model downloads
# os.environ.get("HF_TOKEN")  # no need to set here; huggingface_hub reads it automatically

import uuid
import threading
from pathlib import Path
from flask import Flask, request, jsonify, send_file, send_from_directory
from flask_cors import CORS
import background_remover as br
import video_downloader as vd
import metadata_scraper as ms
import js_scraper as js
import media_compressor as mc
import dubbing_engine as de

# Import authentication
import auth

# Import new scrapers
from scrapers import website_crawler, tiktok_scraper, instagram_scraper
from scrapers import facebook_scraper, twitter_scraper, google_maps_scraper
from scrapers import reddit_scraper, email_verifier, linkedin_scraper
from scrapers import ecommerce_scraper, facebook_ads_scraper

# Project root
# Project root
BASE_DIR = Path(__file__).parent

# Detect if running on Vercel (or read-only environment)
IS_VERCEL = os.environ.get("VERCEL") or os.environ.get("AWS_LAMBDA_FUNCTION_NAME")

if IS_VERCEL:
    # On Vercel, only /tmp is writable
    DOWNLOADS_DIR = Path("/tmp/downloads")
    UPLOADS_DIR = Path("/tmp/uploads")
    # Static files remain in project root (read-only is fine for serving)
    STATIC_DIR = BASE_DIR / "static"
else:
    DOWNLOADS_DIR = BASE_DIR / "downloads"
    UPLOADS_DIR = BASE_DIR / "uploads"
    STATIC_DIR = BASE_DIR / "static"

# Create writable directories
try:
    DOWNLOADS_DIR.mkdir(parents=True, exist_ok=True)
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
except Exception as e:
    print(f"Warning: Could not create directories: {e}")

# Static directory should exist from repo
if not IS_VERCEL and not STATIC_DIR.exists():
    try:
        STATIC_DIR.mkdir(exist_ok=True)
    except: pass

app = Flask(__name__, static_folder=str(STATIC_DIR), static_url_path="")
CORS(app)

# Vercel requires 'app' or 'application' entry point
application = app

# In-memory task store: {task_id: {status, message, file_path, error}}
download_tasks = {}
dubbing_tasks = {}
download_tasks_lock = threading.Lock()
dubbing_tasks_lock = threading.Lock()

# === Configuration ===
# Fixed API Key from auth module
FIXED_API_KEY = auth.get_api_key()

# === Authentication Middleware ===
@app.before_request
def check_authentication():
    """Check authentication for protected routes."""
    # Public routes (no auth required)
    public_routes = ['/health', '/api/auth/login', '/api/auth/logout', '/', '/api_docs.html', '/robots.txt']
    
    if request.path in public_routes or request.path.startswith('/static') or request.path.endswith('.html') or request.path.endswith('.css') or request.path.endswith('.js'):
        return
    
    # Auth is optional for all tool usage as per request
    # "Normal tool use available to all users"
    return


@app.after_request
def add_anti_bot_headers(response):
    """Prevent search engines from indexing API endpoints."""
    if request.path.startswith('/api/'):
        response.headers['X-Robots-Tag'] = 'noindex, nofollow, noarchive, nosnippet'
    return response


@app.route("/robots.txt")
def robots_txt():
    """Block search engine crawlers from API routes."""
    content = (
        "User-agent: *\n"
        "Disallow: /api/\n"
        "Disallow: /downloads/\n"
        "Disallow: /uploads/\n"
        "Allow: /\n"
        "Allow: /api_docs.html\n"
    )
    return content, 200, {'Content-Type': 'text/plain'}

# === Authentication Routes ===
@app.route("/api/auth/login", methods=["POST"])
def api_login():
    """User login endpoint."""
    data = request.get_json() or {}
    email = data.get("email", "").strip()
    password = data.get("password", "").strip()
    
    if not email or not password:
        return jsonify({"error": "Email and password are required"}), 400
    
    if auth.verify_credentials(email, password):
        session_token = auth.create_session(email)
        return jsonify({
            "status": "success",
            "session_token": session_token,
            "api_key": FIXED_API_KEY,
            "email": email
        })
    
    return jsonify({"error": "Invalid credentials"}), 401

@app.route("/api/auth/logout", methods=["POST"])
def api_logout():
    """User logout endpoint."""
    session_token = request.headers.get('X-Session-Token')
    if session_token:
        auth.invalidate_session(session_token)
    return jsonify({"status": "success"})

@app.route("/api/auth/verify", methods=["GET"])
def api_verify():
    """Verify session token."""
    session_token = request.headers.get('X-Session-Token')
    if session_token and auth.verify_session(session_token):
        return jsonify({
            "status": "valid",
            "api_key": FIXED_API_KEY
        })
    return jsonify({"status": "invalid"}), 401




@app.route("/health")
def health():
    """Health check endpoint."""
    return jsonify({"status": "ok", "version": "1.0.0"})



def run_download_task(task_id: str, url: str, format_id: str, audio_only: bool, use_aria2: bool = False, browser: str = None):
    """Background thread for video download."""
    task_dir = DOWNLOADS_DIR / task_id
    task_dir.mkdir(exist_ok=True)

    try:
        import video_downloader as vd

        with download_tasks_lock:
            download_tasks[task_id]["status"] = "downloading"
            download_tasks[task_id]["message"] = "Downloading..."

        success, error_msg = vd.download_video(
            url=url,
            output_dir=str(task_dir),
            quality=format_id or "best",
            audio_only=audio_only,
            cookies_from_browser=browser,
            cookies_file=None,
            use_aria2=use_aria2,
            noplaylist=True,
        )

        if success:
            # Find the downloaded file (exclude .part, .ytdl)
            files = [f for f in task_dir.iterdir() if f.is_file() and not f.name.endswith(".part") and ".ytdl" not in f.name]
            media_files = [f for f in files if f.suffix.lower() in (".mp4", ".mkv", ".webm", ".mp3", ".m4a", ".opus")]
            if not media_files and files:
                media_files = [max(files, key=lambda x: x.stat().st_mtime)]
            if media_files:
                output_file = max(media_files, key=lambda f: f.stat().st_mtime)
                with download_tasks_lock:
                    download_tasks[task_id]["status"] = "completed"
                    download_tasks[task_id]["message"] = "Download complete"
                    download_tasks[task_id]["file_path"] = str(output_file)
                    download_tasks[task_id]["filename"] = output_file.name
            else:
                with download_tasks_lock:
                    download_tasks[task_id]["status"] = "failed"
                    download_tasks[task_id]["error"] = "No output file found"
        else:
            with download_tasks_lock:
                download_tasks[task_id]["status"] = "failed"
                download_tasks[task_id]["error"] = error_msg or "Download failed"
    except Exception as e:
        with download_tasks_lock:
            download_tasks[task_id]["status"] = "failed"
            download_tasks[task_id]["error"] = str(e)


def _update_dubbing_progress(task_id: str, message: str, progress: int):
    """Update task message and progress for live tracking."""
    with dubbing_tasks_lock:
        t = dubbing_tasks.get(task_id)
        if t:
            t["message"] = message
            t["progress"] = min(100, max(0, progress))


def run_dubbing_task(
    task_id: str,
    video_path: str | None,
    target_lang: str,
    voice_provider: str = "elevenlabs",
    voice_id: str | None = None,
    api_key: str | None = None,
    free_voice: str = "female",
    youtube_url: str | None = None,
    groq_api_key: str | None = None,
):
    """Background task for dubbing. Either video_path (uploaded file) or youtube_url must be set."""
    try:
        output_basename = Path(video_path).name if video_path else "youtube_video"
        output_filename = f"dubbed_{output_basename}"
        if not output_filename.endswith((".mp4", ".mkv", ".webm")):
            output_filename = output_filename + ".mp4"
        output_path = UPLOADS_DIR / output_filename

        def progress_cb(msg: str, pct: int):
            _update_dubbing_progress(task_id, msg, pct)

        _update_dubbing_progress(task_id, "Starting pipeline…", 0)

        success, error_msg = de.run_dubbing(
            video_path=video_path or "",
            target_lang=target_lang,
            output_video_path=str(output_path),
            voice_provider=voice_provider,
            voice_id=voice_id,
            api_key=api_key,
            free_voice=free_voice,
            youtube_url=youtube_url,
            progress_callback=progress_cb,
            groq_api_key=groq_api_key,
        )

        if success:
            with dubbing_tasks_lock:
                dubbing_tasks[task_id]["status"] = "completed"
                dubbing_tasks[task_id]["message"] = "Dubbing complete!"
                dubbing_tasks[task_id]["progress"] = 100
                dubbing_tasks[task_id]["file_path"] = str(output_path)
                dubbing_tasks[task_id]["filename"] = output_filename
        else:
            with dubbing_tasks_lock:
                dubbing_tasks[task_id]["status"] = "failed"
                dubbing_tasks[task_id]["error"] = error_msg or "Dubbing engine failed"
    except Exception as e:
        with dubbing_tasks_lock:
            dubbing_tasks[task_id]["status"] = "failed"
            dubbing_tasks[task_id]["error"] = str(e)
    finally:
        # We might want to remove the original uploaded video after dubbing
        # if os.path.isfile(video_path): os.remove(video_path)
        pass


# === API Routes ===

@app.route("/api/formats", methods=["POST"])
def api_formats():
    """Get available formats/qualities for a video URL."""
    data = request.get_json() or {}
    url = data.get("url", "").strip()
    browser = data.get("browser") or None
    if not url:
        return jsonify({"error": "URL is required"}), 400
    try:
        info, formats = vd.get_formats(url, cookies_from_browser=browser)
        if not formats:
            return jsonify({"error": "Could not fetch formats (YouTube might be blocking this request)"}), 500
        return jsonify({"info": info, "formats": formats})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/download", methods=["POST"])
def api_download():
    """Start a video download. Returns task_id for polling."""
    data = request.get_json() or {}
    url = data.get("url", "").strip()
    if not url:
        return jsonify({"error": "URL is required"}), 400

    format_id = data.get("format_id", "best")
    audio_only = data.get("audio_only", False)
    use_aria2 = not data.get("simple_mode", False)
    browser = data.get("browser") or None

    task_id = str(uuid.uuid4())
    with download_tasks_lock:
        download_tasks[task_id] = {
            "status": "pending",
            "message": "Starting...",
            "file_path": None,
            "filename": None,
            "error": None,
        }

    thread = threading.Thread(
        target=run_download_task,
        args=(task_id, url, format_id, audio_only, use_aria2, browser),
        daemon=True,
    )
    thread.start()

    return jsonify({"task_id": task_id})


@app.route("/api/download/status/<task_id>")
def api_download_status(task_id):
    """Poll download status."""
    with download_tasks_lock:
        task = download_tasks.get(task_id)
    if not task:
        return jsonify({"error": "Task not found"}), 404
    return jsonify({
        "status": task["status"],
        "message": task.get("message", ""),
        "filename": task.get("filename"),
        "error": task.get("error"),
    })


@app.route("/api/download/file/<task_id>")
def api_download_file(task_id):
    """Download the completed video file."""
    with download_tasks_lock:
        task = download_tasks.get(task_id)
    if not task or task["status"] != "completed":
        return jsonify({"error": "File not ready or not found"}), 404
    file_path = task.get("file_path")
    filename = task.get("filename", "video.mp4")
    if not file_path or not os.path.isfile(file_path):
        return jsonify({"error": "File not found"}), 404
    return send_file(
        file_path,
        as_attachment=True,
        download_name=filename,
        mimetype="application/octet-stream",
    )


@app.route("/api/metadata", methods=["POST"])
def api_metadata():
    """Scrape video metadata."""
    data = request.get_json() or {}
    url = data.get("url", "").strip()
    browser = data.get("browser") or None
    if not url:
        return jsonify({"error": "URL is required"}), 400

    try:
        meta = ms.scrape_metadata(url, cookies_from_browser=browser)
        if meta:
            return jsonify(meta)
        return jsonify({"error": "Could not extract metadata (YouTube might be blocking this request)"}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/metadata/transcript", methods=["POST"])
def api_transcript_download():
    """Extract and download transcript as a text file."""
    data = request.get_json() or {}
    url = data.get("url", "").strip()
    browser = data.get("browser") or None
    if not url:
        return jsonify({"error": "URL is required"}), 400

    try:
        meta = ms.scrape_metadata(url, cookies_from_browser=browser)
        if not meta or not meta.get("transcript"):
            return jsonify({"error": "No transcript available for this video"}), 404
        
        transcript = meta["transcript"]
        filename = f"{uuid.uuid4()}_transcript.txt"
        file_path = UPLOADS_DIR / filename
        
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(f"Title: {meta.get('title')}\n")
            f.write(f"URL: {url}\n")
            f.write("-" * 20 + "\n\n")
            f.write(transcript)
            
        return send_file(file_path, as_attachment=True, download_name="transcript.txt", mimetype="text/plain")
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/scrape-js", methods=["POST"])
def api_scrape_js():
    """Scrape JS-protected website content."""
    data = request.get_json() or {}
    url = data.get("url", "").strip()
    if not url:
        return jsonify({"error": "URL is required"}), 400

    wait_until = data.get("wait_until", "networkidle")
    
    try:
        result = js.scrape_site_sync(url, wait_until=wait_until)
        if result["status"] == "success":
            return jsonify(result)
        return jsonify({"error": result.get("error", "Scrape failed")}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/remove-background", methods=["POST"])
def api_remove_background():
    """Remove background from uploaded image."""
    if "file" not in request.files:
        return jsonify({"error": "No file uploaded"}), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "No file selected"}), 400

    allowed = {"image/jpeg", "image/png", "image/webp", "image/jpg"}
    if file.content_type not in allowed:
        return jsonify({"error": "Invalid file type. Use JPG, PNG or WEBP"}), 400

    model = request.form.get("model", "isnet-general-use")
    if model not in ("isnet-general-use", "u2net", "u2net_human_seg", "silueta"):
        model = "isnet-general-use"
    
    enhance = request.form.get("enhance", "true").lower() == "true"

    try:
        input_path = UPLOADS_DIR / f"{uuid.uuid4()}_{file.filename}"
        file.save(str(input_path))
        output_path = UPLOADS_DIR / f"{input_path.stem}_nobg.png"

        result = br.remove_background(str(input_path), str(output_path), model=model, enhance=enhance)
        try:
            os.remove(input_path)
        except OSError:
            pass

        if result and os.path.isfile(result):
            return send_file(result, mimetype="image/png", as_attachment=True, download_name="nobg.png")
        return jsonify({"error": "Background removal failed"}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/compress", methods=["POST"])
def api_compress():
    """Compress image or video."""
    if "file" not in request.files:
        return jsonify({"error": "No file uploaded"}), 400

    file = request.files["file"]
    mode = request.form.get("mode", "standard") # For video: fast, standard, extreme. For image: quality %
    
    input_path = UPLOADS_DIR / f"{uuid.uuid4()}_{file.filename}"
    file.save(str(input_path))
    
    ext = input_path.suffix.lower()
    output_path = UPLOADS_DIR / f"{input_path.stem}_compressed{ext if ext != '.png' else '.jpg'}"
    
    try:
        success = False
        if ext in (".jpg", ".jpeg", ".png", ".webp"):
            # Image compression
            q = int(mode) if mode.isdigit() else 70
            success = mc.compress_image(str(input_path), str(output_path), quality=q)
        elif ext in (".mp4", ".mkv", ".mov", ".avi"):
            # Video compression
            success = mc.compress_video(str(input_path), str(output_path), preset=mode)
        else:
            return jsonify({"error": "Unsupported file type"}), 400

        if success and os.path.isfile(output_path):
            return send_file(output_path, as_attachment=True, download_name=f"compressed_{file.filename}")
        return jsonify({"error": "Compression failed"}), 500
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        # Cleanup input
        if os.path.isfile(input_path):
            try: os.remove(input_path)
            except: pass


@app.route("/api/dubbing", methods=["POST"])
def api_dubbing():
    """Start a video dubbing task. Provide either a file upload OR a YouTube URL (one is enough)."""
    youtube_url = (request.form.get("youtube_url") or "").strip()
    file = request.files.get("file") if "file" in request.files else None
    has_file = file and getattr(file, "filename", None)
    voice_provider = request.form.get("voice_provider", "elevenlabs")
    free_voice = request.form.get("free_voice", "female")
    api_key = request.form.get("api_key") or None
    voice_id = request.form.get("voice_id") or None
    target_lang = request.form.get("target_lang", "auto")
    groq_api_key = (request.form.get("groq_api_key") or "").strip() or os.environ.get("GROQ_API_KEY") or None

    if not youtube_url and not has_file:
        return jsonify({"error": "Enter a YouTube URL or upload a video file (one is enough)."}), 400
    if voice_provider == "elevenlabs" and (not api_key or not voice_id):
        return jsonify({"error": "ElevenLabs API Key and Voice ID are required when using ElevenLabs"}), 400

    input_path = None
    if has_file:
        input_path = UPLOADS_DIR / f"{uuid.uuid4()}_{file.filename}"
        file.save(str(input_path))

    task_id = str(uuid.uuid4())
    with dubbing_tasks_lock:
        dubbing_tasks[task_id] = {
            "status": "pending",
            "message": "Starting…",
            "progress": 2,
            "file_path": None,
            "filename": None,
            "error": None,
        }

    thread = threading.Thread(
        target=run_dubbing_task,
        args=(task_id, str(input_path) if input_path else None, target_lang, voice_provider, voice_id, api_key, free_voice, youtube_url or None, groq_api_key),
        daemon=True,
    )
    thread.start()

    return jsonify({"task_id": task_id})


@app.route("/api/dubbing/status/<task_id>")
def api_dubbing_status(task_id):
    """Poll dubbing status."""
    with dubbing_tasks_lock:
        task = dubbing_tasks.get(task_id)
    if not task:
        return jsonify({"error": "Task not found"}), 404
    return jsonify(task)


@app.route("/api/dubbing/file/<task_id>")
def api_dubbing_file(task_id):
    """Download the dubbed video."""
    with dubbing_tasks_lock:
        task = dubbing_tasks.get(task_id)
    if not task or task["status"] != "completed":
        return jsonify({"error": "File not ready"}), 404
    return send_file(
        task["file_path"],
        as_attachment=True,
        download_name=task["filename"]
    )


# === Scraper Routes ===

@app.route("/api/scraper/website", methods=["POST"])
def api_scraper_website():
    """Crawl website content."""
    data = request.get_json() or {}
    url = data.get("url", "").strip()
    max_depth = int(data.get("max_depth", 2))
    max_pages = int(data.get("max_pages", 10))
    
    if not url:
        return jsonify({"error": "URL is required"}), 400
        
    try:
        result = website_crawler.crawl_website(url, max_depth, max_pages)
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/scraper/tiktok", methods=["POST"])
def api_scraper_tiktok():
    """Scrape TikTok data."""
    data = request.get_json() or {}
    type_ = data.get("type", "video") # video, user, hashtag
    query = data.get("query", "").strip()
    
    if not query:
        return jsonify({"error": "Query/URL is required"}), 400
        
    try:
        if type_ == "video":
            result = tiktok_scraper.scrape_tiktok_video(query)
        elif type_ == "user":
            result = tiktok_scraper.scrape_tiktok_user(query)
        elif type_ == "hashtag":
            result = tiktok_scraper.scrape_tiktok_hashtag(query)
        else:
            return jsonify({"error": "Invalid type"}), 400
            
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/scraper/instagram", methods=["POST"])
def api_scraper_instagram():
    """Scrape Instagram data."""
    data = request.get_json() or {}
    type_ = data.get("type", "post") # post, profile, hashtag
    query = data.get("query", "").strip()
    
    if not query:
        return jsonify({"error": "Query/URL is required"}), 400
        
    try:
        if type_ == "post":
            result = instagram_scraper.scrape_instagram_post(query)
        elif type_ == "profile":
            result = instagram_scraper.scrape_instagram_profile(query)
        elif type_ == "hashtag":
            result = instagram_scraper.scrape_instagram_hashtag(query)
        else:
            return jsonify({"error": "Invalid type"}), 400
            
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/scraper/facebook", methods=["POST"])
def api_scraper_facebook():
    """Scrape Facebook data."""
    data = request.get_json() or {}
    type_ = data.get("type", "post") # post, page, video
    query = data.get("query", "").strip()
    
    if not query:
        return jsonify({"error": "Query/URL is required"}), 400
        
    try:
        if type_ == "post":
            result = facebook_scraper.scrape_facebook_post(query)
        elif type_ == "page":
            result = facebook_scraper.scrape_facebook_page(query)
        elif type_ == "video":
            result = facebook_scraper.scrape_facebook_video(query)
        else:
            return jsonify({"error": "Invalid type"}), 400
            
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/scraper/twitter", methods=["POST"])
def api_scraper_twitter():
    """Scrape Twitter data."""
    data = request.get_json() or {}
    type_ = data.get("type", "tweet") # tweet, profile, search
    query = data.get("query", "").strip()
    
    if not query:
        return jsonify({"error": "Query/URL is required"}), 400
        
    try:
        if type_ == "tweet":
            result = twitter_scraper.scrape_twitter_tweet(query)
        elif type_ == "profile":
            result = twitter_scraper.scrape_twitter_profile(query)
        elif type_ == "search":
            result = twitter_scraper.search_twitter(query)
        else:
            return jsonify({"error": "Invalid type"}), 400
            
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/scraper/google-maps", methods=["POST"])
def api_scraper_google_maps():
    """Scrape Google Maps data."""
    data = request.get_json() or {}
    query = data.get("query", "").strip()
    location = data.get("location", "").strip()
    
    if not query:
        return jsonify({"error": "Query is required"}), 400
        
    try:
        result = google_maps_scraper.search_google_maps(query, location)
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/scraper/reddit", methods=["POST"])
def api_scraper_reddit():
    """Scrape Reddit data."""
    data = request.get_json() or {}
    type_ = data.get("type", "post") # post, subreddit, user, search
    query = data.get("query", "").strip()
    
    if not query:
        return jsonify({"error": "Query/URL is required"}), 400
        
    try:
        if type_ == "post":
            result = reddit_scraper.scrape_reddit_post(query)
        elif type_ == "subreddit":
            result = reddit_scraper.scrape_reddit_subreddit(query)
        elif type_ == "user":
            result = reddit_scraper.scrape_reddit_user(query)
        elif type_ == "search":
            result = reddit_scraper.search_reddit(query)
        else:
            return jsonify({"error": "Invalid type"}), 400
            
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/scraper/email-verifier", methods=["POST"])
def api_email_verifier():
    """Verify email addresses."""
    data = request.get_json() or {}
    email = data.get("email", "").strip()
    emails = data.get("emails", []) # List of emails
    check_smtp = data.get("check_smtp", False)
    
    try:
        if emails:
            result = email_verifier.verify_emails_bulk(emails, check_smtp)
        elif email:
            result = email_verifier.verify_email(email, check_smtp)
        else:
            return jsonify({"error": "Email or emails list is required"}), 400
            
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/scraper/linkedin", methods=["POST"])
def api_scraper_linkedin():
    """Scrape LinkedIn data."""
    data = request.get_json() or {}
    url = data.get("url", "").strip()
    
    if not url:
        return jsonify({"error": "Profile URL is required"}), 400
        
    try:
        result = linkedin_scraper.scrape_linkedin_profile(url)
        
        # If successfully scraped, try to extract email
        if result.get("status") == "success" and data.get("extract_email", False):
            email_data = linkedin_scraper.extract_linkedin_email(result["profile"])
            result["email_prediction"] = email_data
            
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/scraper/ecommerce", methods=["POST"])
def api_scraper_ecommerce():
    """Scrape E-commerce product data."""
    data = request.get_json() or {}
    url = data.get("url", "").strip()
    
    if not url:
        return jsonify({"error": "Product URL is required"}), 400
        
    try:
        result = ecommerce_scraper.scrape_ecommerce_product(url)
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route("/api/scraper/facebook-ads", methods=["POST"])
def api_scraper_facebook_ads():
    """Scrape Facebook Ads."""
    data = request.get_json() or {}
    type_ = data.get("type", "search") # search, page
    query = data.get("query", "").strip()
    country = data.get("country", "US")
    
    if not query:
        return jsonify({"error": "Query/Page ID is required"}), 400
        
    try:
        if type_ == "search":
            result = facebook_ads_scraper.search_facebook_ads(query, country)
        elif type_ == "page":
            result = facebook_ads_scraper.get_facebook_page_ads(query, country)
        else:
            return jsonify({"error": "Invalid type"}), 400
            
        return jsonify(result)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# === Frontend ===

@app.route("/<path:filename>")
def serve_static(filename):
    """Serve static files."""
    return send_from_directory(STATIC_DIR, filename)

@app.route("/")
def index():
    """Serve the main frontend."""
    index_path = STATIC_DIR / "index.html"
    if index_path.exists():
        return send_file(index_path, mimetype="text/html")
    return """
    <!DOCTYPE html>
    <html><head><meta charset="utf-8"><title>Media Tools</title></head>
    <body><h1>Media Tools</h1><p>Place index.html in the static folder.</p></body>
    </html>
    """


if __name__ == "__main__":
    import logging
    log = logging.getLogger("werkzeug")
    log.setLevel(logging.ERROR)
    print("Media Tools — http://127.0.0.1:5000")
    app.run(host="0.0.0.0", port=5000, threaded=True, use_reloader=False)
