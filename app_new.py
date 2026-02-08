#!/usr/bin/env python3
"""
Flask backend for Media Tools Suite with Authentication and Advanced Scrapers.
Serves API and frontend for video download, metadata scraping, background removal, and social media scraping.
"""
# Set before any Hugging Face usage: faster cache on Windows, suppress symlink warning
import os
if os.name == "nt":
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS", "1")

import uuid
import threading
from pathlib import Path
from flask import Flask, request, jsonify, send_file, send_from_directory
from flask_cors import CORS

# Import existing modules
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
BASE_DIR = Path(__file__).parent
DOWNLOADS_DIR = BASE_DIR / "downloads"
UPLOADS_DIR = BASE_DIR / "uploads"
STATIC_DIR = BASE_DIR / "static"

DOWNLOADS_DIR.mkdir(exist_ok=True)
UPLOADS_DIR.mkdir(exist_ok=True)
STATIC_DIR.mkdir(exist_ok=True)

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
    public_routes = ['/health', '/api/auth/login', '/api/auth/logout', '/']
    
    if request.path in public_routes or request.path.startswith('/static'):
        return
    
    # Check if accessing API routes
    if request.path.startswith('/api/'):
        # Allow OPTIONS requests for CORS preflight
        if request.method == 'OPTIONS':
            return
        
        # Check session token or API key
        session_token = request.headers.get('X-Session-Token')
        api_key = request.headers.get('X-API-Key') or request.args.get('api_key')
        
        # Verify session token
        if session_token and auth.verify_session(session_token):
            return
        
        # Verify API key
        if api_key and api_key == FIXED_API_KEY:
            return
        
        return jsonify({"error": "Unauthorized: Invalid or missing credentials"}), 401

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
    return jsonify({"status": "ok", "version": "2.0.0"})

# === Existing Video Download Routes ===
def run_download_task(task_id: str, url: str, format_id: str, audio_only: bool, use_aria2: bool = False, browser: str = None):
    """Background thread for video download."""
    task_dir = DOWNLOADS_DIR / task_id
    task_dir.mkdir(exist_ok=True)

    try:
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
            return jsonify({"error": "Could not fetch formats"}), 500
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

# Continue in next part...
