#!/usr/bin/env python3
"""
Advanced Video Metadata & Transcript Scraper
Supports: YouTube, Facebook, Instagram, TikTok
Scrapes: Likes, dislikes, comments, keywords, exact time, and transcripts.
"""

import json
import sys
import yt_dlp
import re
import requests
from datetime import datetime

def parse_subtitle_text(text: str) -> list[dict]:
    """Parse SRT or VTT content into segments."""
    segments = []
    
    # Normalize newlines
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    
    # Regex for timestamps: 00:00:01,000 or 00:00:01.000
    # Matches: (start) --> (end)
    time_pattern = re.compile(r'(\d{1,2}:\d{2}:\d{2}[,.]\d{3})\s*-->\s*(\d{1,2}:\d{2}:\d{2}[,.]\d{3})')
    
    def parse_time(t_str):
        # 00:00:01,500 -> seconds
        t_str = t_str.replace(',', '.')
        parts = t_str.split(':')
        if len(parts) == 3:
            h, m, s = parts
            return int(h) * 3600 + int(m) * 60 + float(s)
        return 0.0

    lines = text.split('\n')
    i = 0
    n = len(lines)
    
    while i < n:
        line = lines[i].strip()
        
        # Check for timestamp line
        m = time_pattern.search(line)
        if m:
            start = parse_time(m.group(1))
            end = parse_time(m.group(2))
            
            # Read text lines until empty line or next number
            text_lines = []
            i += 1
            while i < n:
                l = lines[i].strip()
                if not l: break
                if l.isdigit() and (i + 1 < n and time_pattern.search(lines[i+1])): break
                if time_pattern.search(l):
                    i -= 1
                    break
                
                # Filter VTT garbage
                if l.startswith("WEBVTT") or l.startswith("NOTE") or l.startswith("Kind:") or l.startswith("Language:"):
                    i += 1
                    continue
                    
                text_lines.append(l)
                i += 1
            
            content = " ".join(text_lines).strip()
            content = re.sub(r'<[^>]+>', '', content)
            
            if content:
                segments.append({
                    "start": round(start, 3),
                    "end": round(end, 3),
                    "text": content
                })
        else:
            i += 1
    return segments

def scrape_metadata(url: str, cookies_from_browser: str | None = None) -> dict | None:
    """
    Scrape deep video metadata and transcript.
    """
    is_yt = "youtube" in url.lower() or "youtu.be" in url.lower()
    
    meta = None
    transcript = None

    # Step 1: Use pytubefix for YouTube (Best success for YT)
    if is_yt:
        try:
            from pytubefix import YouTube
            yt = YouTube(url)
            
            # Engagement
            meta = {
                "url": url,
                "platform": "youtube",
                "video_id": yt.video_id,
                "title": yt.title,
                "description": yt.description,
                "upload_date": yt.publish_date.strftime("%Y-%m-%d %H:%M:%S") if yt.publish_date else "Unknown",
                "duration": yt.length,
                "view_count": yt.views,
                "thumbnail": yt.thumbnail_url,
                "channel": yt.author,
                "channel_url": yt.channel_url,
                "keywords": yt.keywords or [],
                "like_count": "N/A", # pytubefix likes is sometimes broken, yt-dlp is better for engagement
                "comment_count": "N/A",
            }

            # Attempt Transcript via youtube_transcript_api (Enhanced)
            try:
                from youtube_transcript_api import YouTubeTranscriptApi
                
                def _process_yt_api_segments(raw_segments):
                    # Convert to standard format {start, end, text}
                    processed = []
                    for s in raw_segments:
                        start = float(s.get('start', 0))
                        dur = float(s.get('duration', 0))
                        processed.append({
                            "start": round(start, 3),
                            "end": round(start + dur, 3),
                            "text": (s.get('text') or "").strip()
                        })
                    return processed

                # Try default English first
                try:
                    entries = YouTubeTranscriptApi.get_transcript(yt.video_id)
                    meta["transcript_segments"] = _process_yt_api_segments(entries)
                    transcript = " ".join([s['text'] for s in meta["transcript_segments"]])
                except Exception:
                    # Fallback: List all and pick first available
                    transcript_list = YouTubeTranscriptApi.list_transcripts(yt.video_id)
                    for t in transcript_list:
                        try:
                            entries = t.fetch()
                            meta["transcript_segments"] = _process_yt_api_segments(entries)
                            transcript = " ".join([s['text'] for s in meta["transcript_segments"]])
                            break
                        except Exception:
                            continue
            except Exception as te:
                print(f"[INFO] Transcript API failed: {te}")
                # Fallback to pytubefix captions
                try:
                    caption = yt.captions.get_by_language_code('en')
                    # pytubefix: caption.json_captions -> dict with 'events'? Or just XML/SRT?
                    # Safer to treat as SRT text if generate_srt_captions
                    if caption:
                        srt_text = caption.generate_srt_captions()
                        meta["transcript_segments"] = parse_subtitle_text(srt_text)
                        transcript = " ".join([s['text'] for s in meta["transcript_segments"]])
                except: pass

        except Exception as e:
            print(f"[INFO] pytubefix metadata failed ({e}), falling back to yt-dlp...")

    # Step 2: Use yt-dlp for engagement and other platforms (or if pytubefix failed)
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": False,
        "skip_download": True,
        "writesubtitles": True,
        "writeautomaticsub": True,
        "subtitleslangs": ["en.*", "all"], # Request English or ALL subs
        "extractor_args": {
            "youtube": {"player_client": ["ios", "android", "web", "web_embedded"]},
            "tiktok": {"app_version": "20.2.1"},
        },
    }

    if cookies_from_browser:
        ydl_opts["cookiesfrombrowser"] = (cookies_from_browser,)

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            if not info:
                return meta # Return what we got from pytubefix if yt-dlp fails
            
            # If we don't have meta yet (non-YouTube) or want to enrich YT meta
            if not meta:
                meta = _normalize_metadata(info, url)
            else:
                # Enrich existing YT meta with yt-dlp's engagement data
                meta["like_count"] = info.get("like_count") or meta.get("like_count")
                meta["comment_count"] = info.get("comment_count") or meta.get("comment_count")
                meta["dislike_count"] = info.get("dislike_count")
                
                # Fetch Dislikes via Return YouTube Dislike API for YouTube
                if is_yt:
                    try:
                        ryd_url = f"https://returnyoutubedislikeapi.com/Votes?videoId={meta['video_id']}"
                        ryd_resp = requests.get(ryd_url, timeout=5)
                        if ryd_resp.status_code == 200:
                            ryd_data = ryd_resp.json()
                            meta["dislike_count"] = ryd_data.get("dislikes", meta["dislike_count"])
                            meta["like_count"] = ryd_data.get("likes", meta["like_count"])
                    except: pass

                if "keywords" not in meta or not meta["keywords"]:
                    meta["keywords"] = info.get("tags") or []
                
                # Exact time if available
                ts = info.get("timestamp")
                if ts:
                    meta["upload_date"] = datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S")

            # Try to get transcript from yt-dlp subtitles if not already found
            if not transcript:
                subs = info.get("requested_subtitles")
                if subs:
                    # Iterate to find English or just the first available
                    sub_info = None
                    # Try English first
                    for lang in subs:
                        if lang.startswith("en"):
                            sub_info = subs[lang]
                            break
                    # If no English, pick any
                    if not sub_info:
                        sub_info = next(iter(subs.values()), None)
                    
                    if sub_info and "url" in sub_info:
                        try:
                            sub_url = sub_info["url"]
                            resp = requests.get(sub_url, timeout=10)
                            if resp.status_code == 200:
                                raw_sub = resp.text
                                # Parse segments using robust parser
                                segs = parse_subtitle_text(raw_sub)
                                if segs:
                                    meta["transcript_segments"] = segs
                                    transcript = " ".join([s['text'] for s in segs])
                        except Exception as e:
                            print(f"[WARN] Failed to download subtitle: {e}")

            meta["transcript"] = transcript
            return meta

    except Exception as e:
        print(f"[ERROR] scrape_metadata deep: {e}", file=sys.stderr)
        return meta # Return what we have


def _normalize_metadata(info: dict, url: str) -> dict:
    ts = info.get("timestamp")
    upload_time = "Unknown"
    if ts:
        upload_time = datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S")
    else:
        ud = info.get("upload_date") # YYYYMMDD
        if ud:
            try: upload_time = f"{ud[:4]}-{ud[4:6]}-{ud[6:]}"
            except: upload_time = ud

    return {
        "url": url,
        "platform": _detect_platform(url),
        "video_id": info.get("id"),
        "title": info.get("title"),
        "description": info.get("description") or "",
        "upload_date": upload_time,
        "duration": info.get("duration"),
        "view_count": info.get("view_count"),
        "like_count": info.get("like_count"),
        "dislike_count": info.get("dislike_count"),
        "comment_count": info.get("comment_count"),
        "thumbnail": info.get("thumbnail"),
        "keywords": info.get("tags") or info.get("keywords") or [],
        "channel": info.get("channel") or info.get("uploader"),
        "channel_url": info.get("channel_url") or info.get("uploader_url"),
    }


def _detect_platform(url: str) -> str:
    u = url.lower()
    if "youtube" in u or "youtu.be" in u: return "youtube"
    if "facebook" in u or "fb." in u: return "facebook"
    if "instagram" in u or "instagr.am" in u: return "instagram"
    if "tiktok" in u: return "tiktok"
    return "unknown"


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("url")
    parser.add_argument("-b", "--browser")
    args = parser.parse_args()

    res = scrape_metadata(args.url, args.browser)
    if res:
        print(json.dumps(res, indent=2, default=str))
    else:
        sys.exit(1)
