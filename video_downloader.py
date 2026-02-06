#!/usr/bin/env python3
"""
Universal Video Downloader - YouTube, Facebook, Instagram, TikTok
Uses: pytubefix (for YouTube bypass) and yt-dlp (for others).
"""

import os
import sys
import yt_dlp
import re

PLATFORMS = ["youtube", "facebook", "instagram", "tiktok"]


def is_supported_url(url: str) -> bool:
    """Check if URL is from a supported platform."""
    url_lower = url.lower()
    domains = [
        "youtube.com", "youtu.be",
        "facebook.com", "fb.com", "fb.watch",
        "instagram.com", "instagr.am",
        "tiktok.com", "vm.tiktok.com",
    ]
    return any(d in url_lower for d in domains)


def _is_youtube(url: str) -> bool:
    return "youtube" in url.lower() or "youtu.be" in url.lower()


def get_formats(url: str, cookies_from_browser: str | None = None) -> tuple[dict | None, list[dict]]:
    """Get video info and available formats."""
    
    if _is_youtube(url):
        try:
            from pytubefix import YouTube
            from pytubefix.cli import on_progress
            
            yt = YouTube(url, on_progress_callback=on_progress)
            
            inf = {
                "title": yt.title,
                "thumbnail": yt.thumbnail_url,
                "duration": yt.length
            }
            
            presets = [
                {"id": "best", "label": "Best (recommended)", "height": "", "ext": "mp4", "note": "", "filesize": 0},
                {"id": "worst", "label": "Smallest / Fastest", "height": "", "ext": "mp4", "note": "", "filesize": 0},
            ]
            
            formats = []
            seen = set()
            for s in yt.streams:
                fid = str(s.itag)
                if fid in seen: continue
                seen.add(fid)
                
                res = s.resolution or ""
                ext = s.subtype or "mp4"
                label = f"{res} {ext}"
                if s.includes_audio_track and s.includes_video_track:
                    label += " (video+audio)"
                elif s.includes_video_track:
                    label += " (video only)"
                elif s.includes_audio_track:
                    label += " (audio only)"
                
                formats.append({
                    "id": fid,
                    "label": label,
                    "height": res.replace("p", ""),
                    "ext": ext,
                    "note": "",
                    "filesize": s.filesize_approx or 0
                })
            
            # Sort formats
            def sort_key(x):
                h = 0
                try: h = int(x.get("height") or 0)
                except: pass
                pref = 0 if "(video+audio)" in x.get("label", "").lower() else 1
                return (pref, -h)
            
            formats.sort(key=sort_key)
            return inf, presets + formats[:25]
            
        except Exception as e:
            print(f"[INFO] pytubefix failed ({e}), falling back to yt-dlp...")

    # yt-dlp fallback for all (including YouTube if pytubefix fails)
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": False,
        "skip_download": True,
        "noplaylist": True,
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
                return None, []
            
            formats = info.get("formats") or []
            out = []
            seen = set()
            
            presets = [
                {"id": "best", "label": "Best (recommended)", "height": "", "ext": "mp4", "note": "", "filesize": 0},
                {"id": "worst", "label": "Smallest / Fastest", "height": "", "ext": "mp4", "note": "", "filesize": 0},
            ]

            for f in formats:
                fid = str(f.get("format_id") or f.get("format") or "")
                if not fid or fid in seen:
                    continue
                
                vcodec = (f.get("vcodec") or "none").lower()
                acodec = (f.get("acodec") or "none").lower()
                height = f.get("height") or f.get("resolution") or ""
                ext = f.get("ext", "mp4")
                note = f.get("format_note") or ""
                filesize = f.get("filesize") or f.get("filesize_approx") or 0
                
                if "none" not in vcodec and "none" not in acodec:
                    label = f"{height or '?'}p {ext} (video+audio)" if height else f"{ext} (video+audio)"
                elif "none" not in vcodec:
                    label = f"{height or '?'}p video only" if height else "video only"
                elif "none" not in acodec:
                    label = f"audio {ext}"
                else:
                    continue
                
                out.append({
                    "id": fid, 
                    "label": label, 
                    "height": height, 
                    "ext": ext, 
                    "note": note, 
                    "filesize": filesize
                })
                seen.add(fid)

            def sort_key(x):
                h = 0
                try: h = int(x.get("height") or 0)
                except: pass
                pref = 0 if "video+audio" in x.get("label", "").lower() else 1
                return (pref, -h)

            out.sort(key=sort_key)
            
            inf = {
                "title": info.get("title"), 
                "thumbnail": info.get("thumbnail"), 
                "duration": info.get("duration")
            }
            return inf, presets + out[:25]
            
    except Exception as e:
        print(f"[ERROR] get_formats: {e}", file=sys.stderr)
        return None, []


def download_video(
    url: str,
    output_dir: str = "downloads",
    quality: str = "best",
    audio_only: bool = False,
    cookies_from_browser: str | None = None,
    cookies_file: str | None = None,
    use_aria2: bool = False,
    noplaylist: bool = True,
) -> tuple[bool, str | None]:
    """Download video from URL."""
    os.makedirs(output_dir, exist_ok=True)

    if _is_youtube(url):
        try:
            from pytubefix import YouTube
            
            yt = YouTube(url)
            if audio_only:
                stream = yt.streams.get_audio_only()
            elif quality and quality not in ("best", "worst") and quality.isdigit():
                stream = yt.streams.get_by_itag(int(quality))
            else:
                if quality == "worst":
                    stream = yt.streams.filter(progressive=True, file_extension='mp4').order_by('resolution').asc().first()
                else:
                    stream = yt.streams.filter(progressive=True, file_extension='mp4').order_by('resolution').desc().first()
                if not stream:
                    stream = yt.streams.get_highest_resolution()
            
            if stream:
                print(f"Downloading {yt.title} via pytubefix...")
                stream.download(output_path=output_dir)
                return True, None
        except Exception as e:
            print(f"[INFO] pytubefix download failed ({e}), falling back to yt-dlp...")

    # yt-dlp fallback
    out_tmpl = os.path.join(output_dir, "%(title)s [%(id)s].%(ext)s")
    
    if audio_only:
        format_selector = "bestaudio/best"
        postprocessors = [{
            "key": "FFmpegExtractAudio",
            "preferredcodec": "mp3",
            "preferredquality": "192",
        }]
    elif quality == "best":
        format_selector = "bestvideo+bestaudio/best"
    elif quality == "worst":
        format_selector = "worstvideo+worstaudio/worst"
    else:
        format_selector = f"{quality}+bestaudio/best"

    ydl_opts = {
        "outtmpl": out_tmpl,
        "format": format_selector,
        "merge_output_format": "mp4",
        "noplaylist": noplaylist,
        "extractor_args": {
            "youtube": {"player_client": ["ios", "android", "web", "web_embedded"]},
            "tiktok": {"app_version": "20.2.1"},
        },
    }

    if audio_only:
        ydl_opts["postprocessors"] = postprocessors

    if cookies_from_browser:
        ydl_opts["cookiesfrombrowser"] = (cookies_from_browser,)

    if use_aria2:
        ydl_opts["external_downloader"] = "aria2c"
        ydl_opts["external_downloader_args"] = ["-x", "16", "-s", "16", "-k", "1M"]

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
        return True, None
    except Exception as e:
        return False, str(e)


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Download videos from YouTube, etc.")
    parser.add_argument("url", nargs="+", help="Video URL(s)")
    parser.add_argument("-o", "--output", default="downloads", help="Output directory")
    parser.add_argument("-q", "--quality", default="best", help="Quality: best, worst, or format id")
    parser.add_argument("--audio-only", action="store_true", help="Audio only MP3")

    args = parser.parse_args()

    success_count = 0
    for u in args.url:
        success, err = download_video(u, args.output, args.quality, args.audio_only)
        if success: success_count += 1
        else: print(f"Error {u}: {err}")

    print(f"\n  Done: {success_count}/{len(args.url)}")
    sys.exit(0 if success_count == len(args.url) else 1)


if __name__ == "__main__":
    main()
