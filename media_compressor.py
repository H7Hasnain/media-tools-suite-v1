#!/usr/bin/env python3
"""
Media Compressor - Images and Videos
Uses PIL for images and FFmpeg for videos.
"""

import os
import subprocess
import sys
from pathlib import Path

def compress_image(input_path: str, output_path: str, quality: int = 70, max_width: int = 1920) -> bool:
    """
    Compress image by adjusting quality and resizing if too large.
    """
    try:
        from PIL import Image
        with Image.open(input_path) as img:
            # Convert to RGB if necessary (e.g. RGBA/PNG to JPEG)
            if img.mode in ("RGBA", "P"):
                img = img.convert("RGB")
            
            # Resize if too large
            if img.width > max_width:
                height = int(img.height * (max_width / img.width))
                img = img.resize((max_width, height), Image.Resampling.LANCZOS)
            
            img.save(output_path, "JPEG", optimize=True, quality=quality)
        return True
    except Exception as e:
        print(f"[ERROR] compress_image: {e}", file=sys.stderr)
        return False

def compress_video(input_path: str, output_path: str, preset: str = "standard") -> bool:
    """
    Compress video using FFmpeg with x264 encoder.
    Presets: fast (low compression), standard (medium), extreme (high compression)
    """
    crf_map = {
        "fast": "22",      # Higher quality, larger file
        "standard": "28",  # Balanced
        "extreme": "34"    # Lower quality, very small file
    }
    crf = crf_map.get(preset, "28")
    
    # Command: ffmpeg -i input -vcodec libx264 -crf 28 -preset faster -acodec aac output.mp4
    cmd = [
        "ffmpeg", "-y", "-i", input_path,
        "-vcodec", "libx264",
        "-crf", crf,
        "-preset", "faster",
        "-acodec", "aac",
        "-b:a", "128k",
        "-movflags", "+faststart", # For web streaming
        output_path
    ]
    
    try:
        # We use a timeout to prevent hanging
        process = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=300)
        if process.returncode == 0:
            return True
        else:
            print(f"[ERROR] FFmpeg failed: {process.stderr}", file=sys.stderr)
            return False
    except Exception as e:
        print(f"[ERROR] compress_video: {e}", file=sys.stderr)
        return False

if __name__ == "__main__":
    # Quick CLI test
    if len(sys.argv) < 3:
        print("Usage: compressor.py <input> <output> [preset/quality]")
        sys.exit(1)
    
    inp, outp = sys.argv[1], sys.argv[2]
    ext = Path(inp).suffix.lower()
    
    if ext in (".jpg", ".jpeg", ".png", ".webp"):
        q = int(sys.argv[3]) if len(sys.argv) > 3 else 70
        if compress_image(inp, outp, quality=q):
            print(f"[OK] Image compressed: {outp}")
    elif ext in (".mp4", ".mkv", ".mov", ".avi"):
        p = sys.argv[3] if len(sys.argv) > 3 else "standard"
        if compress_video(inp, outp, preset=p):
            print(f"[OK] Video compressed: {outp}")
    else:
        print(f"Unsupported extension: {ext}")
