#!/usr/bin/env python3
"""
Advanced Video Dubbing Engine
1. Extracts audio from video (or uses YouTube transcript when URL provided).
2. Transcribes with timestamps: Vosk (primary, offline) or YouTube transcript API
   for YouTube URLs; Whisper as fallback only.
3. Translates text (or keeps original if target = detected).
4. Synthesizes voice (ElevenLabs or free male/female via Edge TTS).
5. Merges tracks into a multi-audio video.
"""

import asyncio
import os
import re
import sys
import uuid
import io
import json
import wave
import requests
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

try:
    from pydub import AudioSegment
except ImportError:
    AudioSegment = None

try:
    from deep_translator import GoogleTranslator
except ImportError:
    GoogleTranslator = None

import metadata_scraper as ms

# Parallel workers for translation and TTS (faster end-to-end)
MAX_TRANSLATE_WORKERS = 8
MAX_TTS_WORKERS = 6

# Windows: avoid Hugging Face symlink issues when Whisper is used as fallback
if sys.platform == "win32":
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS", "1")

# Free TTS: Edge-TTS voice names by locale (male / female)
EDGE_TTS_VOICES = {
    "en-US": {"male": "en-US-GuyNeural", "female": "en-US-JennyNeural"},
    "en-GB": {"male": "en-GB-RyanNeural", "female": "en-GB-SoniaNeural"},
    "hi-IN": {"male": "hi-IN-MadhurNeural", "female": "hi-IN-SwaraNeural"},
    "ur-PK": {"male": "ur-PK-AsadNeural", "female": "ur-PK-UzmaNeural"},
    "es-ES": {"male": "es-ES-AlvaroNeural", "female": "es-ES-ElviraNeural"},
    "fr-FR": {"male": "fr-FR-HenriNeural", "female": "fr-FR-DeniseNeural"},
    "de-DE": {"male": "de-DE-ConradNeural", "female": "de-DE-KatjaNeural"},
    "pt-BR": {"male": "pt-BR-AntonioNeural", "female": "pt-BR-FranciscaNeural"},
    "ar-SA": {"male": "ar-SA-HamedNeural", "female": "ar-SA-ZariyahNeural"},
    "zh-CN": {"male": "zh-CN-YunxiNeural", "female": "zh-CN-XiaoxiaoNeural"},
    "ja-JP": {"male": "ja-JP-KeitaNeural", "female": "ja-JP-NanamiNeural"},
}
# Map Whisper/Google lang codes to Edge-TTS locale
LANG_TO_EDGE_LOCALE = {
    "en": "en-US", "hi": "hi-IN", "ur": "ur-PK", "es": "es-ES", "fr": "fr-FR",
    "de": "de-DE", "pt": "pt-BR", "ar": "ar-SA", "zh": "zh-CN", "ja": "ja-JP",
}
DEFAULT_EDGE_LOCALE = "en-US"

# Vosk model path (set VOSK_MODEL_PATH env or use default under project)
_VOSK_MODEL_DOWNLOADED = False


def _vosk_model_path():
    global _VOSK_MODEL_DOWNLOADED
    path = os.environ.get("VOSK_MODEL_PATH")
    if path and os.path.isdir(path):
        return path
    base = Path(__file__).resolve().parent / "vosk_models"
    for name in ["vosk-model-small-en-us-0.15", "vosk-model-en-us-0.22", "model"]:
        p = base / name
        if p.is_dir():
            return str(p)
    # Optional: auto-download small English model (~40MB) on first use
    if not _VOSK_MODEL_DOWNLOADED:
        _VOSK_MODEL_DOWNLOADED = True
        try:
            import urllib.request
            import zipfile
            base.mkdir(parents=True, exist_ok=True)
            zip_path = base / "vosk-model-small-en-us-0.15.zip"
            url = "https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip"
            if not (base / "vosk-model-small-en-us-0.15").is_dir():
                print("[Vosk] Downloading small English model (one-time, ~40MB)...")
                urllib.request.urlretrieve(url, zip_path, lambda i, b, t: None)
                with zipfile.ZipFile(zip_path, "r") as z:
                    z.extractall(base)
                zip_path.unlink(missing_ok=True)
            p = base / "vosk-model-small-en-us-0.15"
            if p.is_dir():
                return str(p)
        except Exception as e:
            print(f"[Vosk] Auto-download failed: {e}. Set VOSK_MODEL_PATH or place model in {base}")
    return None


def _ensure_wav_16k_mono(audio_path: str, out_path: str):
    """Convert audio to 16kHz mono WAV for Vosk. Uses FFmpeg."""
    cmd = [
        "ffmpeg", "-y", "-i", audio_path,
        "-ar", "16000", "-ac", "1",
        "-acodec", "pcm_s16le",
        out_path
    ]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if r.returncode != 0 or not os.path.isfile(out_path):
        raise RuntimeError("FFmpeg failed to convert audio to 16kHz mono WAV.")


def transcribe_with_vosk(audio_path: str):
    """
    Transcribe using Vosk (offline, no Hugging Face). Returns (segments, lang).
    Segments are phrase-level by grouping words with short pauses.
    """
    model_path = _vosk_model_path()
    if not model_path:
        return None, None
    try:
        from vosk import Model, KaldiRecognizer
    except ImportError:
        return None, None
    if not os.path.isfile(audio_path) or os.path.getsize(audio_path) < 1000:
        return None, None
    wav_path = audio_path
    if audio_path.lower().endswith(".mp3"):
        wav_path = tempfile.mktemp(suffix=".wav")
        try:
            _ensure_wav_16k_mono(audio_path, wav_path)
        except Exception as e:
            print(f"[Vosk] WAV conversion failed: {e}")
            return None, None
    try:
        wf = wave.open(wav_path, "rb")
        if wf.getnchannels() != 1 or wf.getsampwidth() != 2 or wf.getframerate() != 16000:
            wf.close()
            alt = tempfile.mktemp(suffix=".wav")
            _ensure_wav_16k_mono(wav_path, alt)
            if wav_path != audio_path:
                os.unlink(wav_path)
            wav_path = alt
            wf = wave.open(wav_path, "rb")
        model = Model(model_path)
        rec = KaldiRecognizer(model, wf.getframerate())
        rec.SetWords(True)
        results = []
        while True:
            data = wf.readframes(4000)
            if len(data) == 0:
                break
            if rec.AcceptWaveform(data):
                part = json.loads(rec.Result())
                results.append(part)
        part = json.loads(rec.FinalResult())
        if part.get("result"):
            results.append(part)
        wf.close()
        if wav_path != audio_path and os.path.isfile(wav_path):
            os.unlink(wav_path)
        words = []
        for part in results:
            words.extend(part.get("result") or [])
        if not words:
            return None, None
        # Group words into segments by pause (gap > 0.8 sec = new segment)
        segments = []
        seg_start = words[0]["start"]
        seg_end = words[0]["end"]
        seg_text = [words[0]["word"]]
        for w in words[1:]:
            gap = w["start"] - seg_end
            if gap > 0.8:
                segments.append({
                    "start": round(seg_start, 2),
                    "end": round(seg_end, 2),
                    "text": " ".join(seg_text).strip()
                })
                seg_start = w["start"]
                seg_text = [w["word"]]
            else:
                seg_text.append(w["word"])
            seg_end = w["end"]
        segments.append({
            "start": round(seg_start, 2),
            "end": round(seg_end, 2),
            "text": " ".join(seg_text).strip()
        })
        return segments, "en"
    except Exception as e:
        print(f"[Vosk] Transcription failed: {e}")
        return None, None


def parse_subtitle_text(text: str) -> list[dict]:
    """Parse SRT or VTT content into segments."""
    segments = []
    
    # Normalize newlines
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    
    # Regex for timestamps: 00:00:01,000 or 00:00:01.000
    # Matches: (start) --> (end)
    # VTT might have extra styling after end time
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
            
            # Read text lines until empty line or next number/timestamp
            text_lines = []
            i += 1
            while i < n:
                l = lines[i].strip()
                if not l:
                    break
                # If strictly digits (SRT index), break
                if l.isdigit() and (i + 1 < n and time_pattern.search(lines[i+1])):
                    break
                # If timestamp, track back
                if time_pattern.search(l):
                    i -= 1 # Backtrack
                    break
                
                # Filter VTT garbage
                if l.startswith("WEBVTT") or l.startswith("NOTE") or l.startswith("Kind:") or l.startswith("Language:"):
                    i += 1
                    continue
                    
                text_lines.append(l)
                i += 1
            
            content = " ".join(text_lines).strip()
            # Remove HTML tags like <c> or <i>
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


def transcribe_with_youtube(video_id: str, url: str | None = None) -> tuple[list[dict] | None, str | None]:
    """
    Robust transcript fetch:
    1. YouTubeTranscriptApi (get_transcript) - Default
    2. YouTubeTranscriptApi (list_transcripts) - Fallback lang
    3. pytubefix (captions) - Fallback SRT parsing
    """
    # 1. YouTubeTranscriptApi
    try:
        from youtube_transcript_api import YouTubeTranscriptApi
    except ImportError:
        pass
    else:
        def _raw_to_segments(raw):
            seg = []
            for d in raw:
                s = float(d.get("start", 0))
                dur = float(d.get("duration", 0))
                txt = (d.get("text") or "").strip()
                if txt:
                    seg.append({"start": round(s, 2), "end": round(s + dur, 2), "text": txt})
            return seg

        try:
            # Try English first
            raw = YouTubeTranscriptApi.get_transcript(video_id)
            if raw: return _raw_to_segments(raw), "en"
        except Exception:
            # Try any available
            try:
                t_list = YouTubeTranscriptApi.list_transcripts(video_id)
                for t in t_list:
                    try:
                        raw = t.fetch()
                        lang = getattr(t, "language_code", "en")
                        return _raw_to_segments(raw), lang
                    except: continue
            except: pass

    # 2. pytubefix Fallback (Downloads SRT)
    if url:
        try:
            from pytubefix import YouTube
            yt = YouTube(url)
            # Try to get English or any caption
            captions = yt.captions
            tgt = None
            if 'a.en' in captions: tgt = captions['a.en']
            elif 'en' in captions: tgt = captions['en']
            else:
                # Pick first
                keys = list(captions.keys())
                if keys: tgt = captions[keys[0]]
            
            if tgt:
                srt_data = tgt.generate_srt_captions()
                segs = parse_subtitle_text(srt_data)
                if segs:
                    return segs, tgt.code if hasattr(tgt, 'code') else "en"
        except Exception as e:
            print(f"[WARN] pytubefix transcript failed: {e}")

    return None, None


def _extract_youtube_video_id(url: str) -> str | None:
    """Extract video ID from YouTube URL (watch, shorts, embed, youtu.be)."""
    if not url or not url.strip():
        return None
    s = url.strip()
    patterns = [
        r"(?:youtube\.com/watch\?v=|youtube\.com/shorts/|youtu\.be/|youtube\.com/embed/)([a-zA-Z0-9_-]{11})",
        r"^([a-zA-Z0-9_-]{11})$",
    ]
    for p in patterns:
        m = re.search(p, s)
        if m:
            return m.group(1)
    return None


# Global session cache for Whisper (fallback only)
_WHISPER_MODEL = None


def get_whisper_model():
    global _WHISPER_MODEL
    if _WHISPER_MODEL is None:
        try:
            from faster_whisper import WhisperModel
            # "tiny" is much faster than "base"; set WHISPER_MODEL=base for better quality
            model_size = os.environ.get("WHISPER_MODEL", "tiny")
            _WHISPER_MODEL = WhisperModel(model_size, device="cpu", compute_type="int8")
        except ImportError:
            print("[ERROR] faster-whisper not installed. pip install faster-whisper")
        except Exception as e:
            print(f"[ERROR] Loading Whisper model failed: {e}")
    return _WHISPER_MODEL


def extract_audio(video_path: str, audio_path: str):
    """Extract audio from video using FFmpeg (multi-threaded). Raises on failure."""
    if not os.path.isfile(video_path):
        raise FileNotFoundError(f"Video file not found: {video_path}")
    cmd = ["ffmpeg", "-y", "-threads", "0", "-i", video_path, "-vn", "-acodec", "libmp3lame", "-q:a", "2", audio_path]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        err = (r.stderr or r.stdout or "")[-500:]
        raise RuntimeError(f"FFmpeg failed to extract audio: {err}")
    if not os.path.isfile(audio_path) or os.path.getsize(audio_path) < 1000:
        raise RuntimeError("Extracted audio is missing or too small (video may have no audio track).")


def _words_to_phrase_segments(words: list, max_duration: float = 2.8, max_words: int = 12) -> list:
    """
    Group word-level items (with start/end) into phrase segments for accurate dubbing.
    Breaks on natural boundaries: max duration ~2.8s or ~12 words so TTS gets natural phrases.
    """
    if not words:
        return []
    segments = []
    seg_start = float(words[0].get("start", 0))
    seg_end = float(words[0].get("end", 0))
    seg_text = [(words[0].get("word") or "").strip()]
    for w in words[1:]:
        start = float(w.get("start", seg_end))
        end = float(w.get("end", start + 0.1))
        word = (w.get("word") or "").strip()
        if not word:
            seg_end = end
            continue
        duration = seg_end - seg_start
        if duration >= max_duration or len(seg_text) >= max_words:
            if seg_text and seg_end > seg_start:
                segments.append({
                    "start": round(seg_start, 3),
                    "end": round(seg_end, 3),
                    "text": " ".join(seg_text).strip()
                })
            seg_start = start
            seg_text = [word]
        else:
            seg_text.append(word)
        seg_end = end
    if seg_text and seg_end > seg_start:
        segments.append({
            "start": round(seg_start, 3),
            "end": round(seg_end, 3),
            "text": " ".join(seg_text).strip()
        })
    return segments


def transcribe_with_groq(audio_path: str, api_key: str):
    """
    Transcribe using Groq Whisper API with word-level timestamps for high-quality dubbing.
    Returns (segments, lang). Segments are phrase-aligned from words for precise placement.
    """
    if not api_key or not os.path.isfile(audio_path) or os.path.getsize(audio_path) < 100:
        return None, None
    size_mb = os.path.getsize(audio_path) / (1024 * 1024)
    if size_mb > 24:
        print("[Groq] Audio >24MB; using first 24MB for transcription (or chunk in future).")
    try:
        from groq import Groq
    except ImportError:
        return None, None
    try:
        client = Groq(api_key=api_key.strip())
        with open(audio_path, "rb") as f:
            # Use whisper-large-v3 for best quality; word + segment timestamps
            transcription = client.audio.transcriptions.create(
                file=f,
                model="whisper-large-v3",
                response_format="verbose_json",
                timestamp_granularities=["word", "segment"],
                temperature=0.0,
            )
        # Parse: support both object and dict (OpenAI-compatible verbose_json + timestamp_granularities)
        segments_out = []
        lang = "en"
        raw_segments = getattr(transcription, "segments", None) or (transcription.get("segments") if isinstance(transcription, dict) else None)
        if raw_segments:
            all_words = []
            for seg in raw_segments:
                seg_dict = seg if isinstance(seg, dict) else None
                words_list = (seg.get("words") if seg_dict is not None else None) or (getattr(seg, "words", None) if not isinstance(seg, dict) else None)
                if words_list:
                    for w in words_list:
                        wd = w if isinstance(w, dict) else {}
                        word = w.get("word", "") if isinstance(w, dict) else (getattr(w, "word", "") or "")
                        st = w.get("start", 0) if isinstance(w, dict) else getattr(w, "start", 0)
                        en = w.get("end", 0) if isinstance(w, dict) else getattr(w, "end", 0)
                        all_words.append({"word": (word or "").strip(), "start": float(st), "end": float(en)})
                else:
                    start = (seg.get("start", 0) if isinstance(seg, dict) else getattr(seg, "start", 0))
                    end = (seg.get("end", 0) if isinstance(seg, dict) else getattr(seg, "end", 0))
                    text = (seg.get("text", "") or getattr(seg, "text", "") or "").strip()
                    if text:
                        segments_out.append({"start": round(float(start), 3), "end": round(float(end), 3), "text": text})
            # Prefer word-level phrase segments when we have any words (best for dubbing)
            if all_words:
                segments_out = _words_to_phrase_segments(all_words)
            elif not segments_out and raw_segments:
                for seg in raw_segments:
                    start = (seg.get("start", 0) if isinstance(seg, dict) else getattr(seg, "start", 0))
                    end = (seg.get("end", 0) if isinstance(seg, dict) else getattr(seg, "end", 0))
                    text = (seg.get("text", "") or getattr(seg, "text", "") or "").strip()
                    if text:
                        segments_out.append({"start": round(float(start), 3), "end": round(float(end), 3), "text": text})
        if not segments_out and getattr(transcription, "text", None):
            text = (getattr(transcription, "text", "") or "").strip()
            if text:
                segments_out = [{"start": 0.0, "end": 1.0, "text": text}]
        lang = getattr(transcription, "language", None) or (transcription.get("language") if isinstance(transcription, dict) else None) or lang
        if segments_out:
            return segments_out, (lang or "en")
        return None, None
    except Exception as e:
        print(f"[Groq] Transcription failed: {e}")
        return None, None


def transcribe_with_whisper(audio_path: str):
    """Transcribe using Whisper (fallback). Returns (segments, lang)."""
    model = get_whisper_model()
    if not model:
        return [], "en"
    if not os.path.isfile(audio_path) or os.path.getsize(audio_path) < 100:
        return [], "en"
    # beam_size=1 is fastest for short videos
    beam_size = int(os.environ.get("WHISPER_BEAM_SIZE", "1"))
    segments, info = model.transcribe(audio_path, beam_size=max(1, min(beam_size, 5)))
    result = []
    for segment in segments:
        result.append({
            "start": segment.start,
            "end": segment.end,
            "text": segment.text.strip()
        })
    lang = getattr(info, "language", None) or "en"
    return result, lang


def transcribe_audio(audio_path: str, prefer_vosk: bool = True, groq_api_key: str | None = None):
    """
    Transcribe audio with timestamps. When groq_api_key is set, uses Groq (word-level) first for best quality.
    Then Vosk (offline), then Whisper. Returns (segments, language_code).
    """
    if not os.path.isfile(audio_path) or os.path.getsize(audio_path) < 100:
        return [], "en"
    if groq_api_key and groq_api_key.strip():
        segs, lang = transcribe_with_groq(audio_path, groq_api_key)
        if segs:
            return segs, lang or "en"
    if prefer_vosk:
        segs, lang = transcribe_with_vosk(audio_path)
        if segs:
            return segs, lang or "en"
    segs, lang = transcribe_with_whisper(audio_path)
    return segs, lang or "en"

def _translate_one(seg: dict, target_lang: str) -> dict:
    """Translate a single segment (for parallel execution)."""
    try:
        t = GoogleTranslator(source="auto", target=target_lang)
        seg["translated_text"] = t.translate(seg["text"])
    except Exception:
        seg["translated_text"] = seg.get("text", "")
    return seg


def _translate_batch_groq(texts: list[str], target_lang: str, api_key: str) -> list[str]:
    """Translate a batch of texts using Groq (Llama 3). Returns list of translated strings."""
    try:
        from groq import Groq
        client = Groq(api_key=api_key)
        
        # Batching to avoid context limits, but for dubbing segments usually 50-100 items is fine.
        # We'll do it in one go for typical video lengths (~5-10 mins).
        
        prompt = (
            f"Translate the following list of sentences to language code '{target_lang}'. "
            "Maintain the tone and meaning. "
            "Return ONLY a JSON array of strings in the exact same order. "
            "Do not include any explanation or markdown formatting (like ```json)."
            f"\n\nInput: {json.dumps(texts)}"
        )
        
        completion = client.chat.completions.create(
            model="llama3-70b-8192",
            messages=[
                {"role": "system", "content": "You are a professional translator helper. Output only valid JSON."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.1
        )
        res = completion.choices[0].message.content.strip()
        # Cleanup
        if res.startswith("`"): res = res.strip("`").replace("json", "").strip()
        
        translated = json.loads(res)
        if isinstance(translated, list) and len(translated) == len(texts):
            return translated
        else:
            print("[Groq Translate] Mismatch in length or format.")
            return []
    except Exception as e:
        print(f"[Groq Translate] Failed: {e}")
        return []

def translate_segments(segments, target_lang="hi", groq_api_key: str | None = None, progress_callback: callable = None, start_pct=30, end_pct=45):
    """
    Translate segments to target language.
    Uses Groq (Llama 3) if key provided (Higher quality), otherwise Google Translator (Faster/Free).
    """
    if not segments:
        return segments
    
    total_segs = len(segments)
    
    # helper to update progress
    def _update_prog(current_idx):
        if progress_callback and total_segs > 0:
            # Map current_idx (0..total_segs) to range [start_pct, end_pct]
            fraction = min(1.0, current_idx / total_segs)
            p = start_pct + int(fraction * (end_pct - start_pct))
            progress_callback(f"Translating to {target_lang}…", p)

    # Groq Path
    if groq_api_key:
        texts = [s.get("text", "") for s in segments]
        chunk_size = 50
        translated_all = []
        
        for i in range(0, len(texts), chunk_size):
            chunk = texts[i:i+chunk_size]
            tr_chunk = _translate_batch_groq(chunk, target_lang, groq_api_key)
            
            # Fallback to Google if Groq fails
            if not tr_chunk:
                print(f"[Translate] Groq failed for chunk {i}, falling back to Google.")
                # Recursively call but for this chunk only, forcing Google path
                fallback_res = translate_segments(
                    [{"text": t} for t in chunk], 
                    target_lang, 
                    groq_api_key=None,
                    progress_callback=None # Don't nest progress for fallback
                )
                tr_chunk = [s["translated_text"] for s in fallback_res]
            
            translated_all.extend(tr_chunk)
            _update_prog(min(len(texts), i + chunk_size))
            
        if len(translated_all) == len(segments):
            for i, txt in enumerate(translated_all):
                segments[i]["translated_text"] = txt
            return segments

    # Google Translate Path (Batching for Speed)
    # deeply_translator supports translate_batch which is much faster than threaded single calls
    try:
        texts = [s.get("text", "") for s in segments]
        
        # Batch size for Google (avoid huge payloads)
        # 10-20 items or ~2000 chars usually safe
        BATCH_SIZE = 15 
        translated_all = []
        
        translator = GoogleTranslator(source="auto", target=target_lang)
        
        for i in range(0, len(texts), BATCH_SIZE):
            batch = texts[i:i+BATCH_SIZE]
            try:
                # Batch translate
                res = translator.translate_batch(batch)
                if not res: 
                    res = batch # Fallback to original
            except Exception as e:
                print(f"[Translate] Batch failed: {e}")
                res = batch
                
            translated_all.extend(res)
            _update_prog(min(len(texts), i + BATCH_SIZE))
            
        if len(translated_all) == len(segments):
            for i, txt in enumerate(translated_all):
                segments[i]["translated_text"] = txt
            return segments
            
    except Exception as e:
        print(f"[Translate] Batch method failed completely: {e}")
        # Fallback to very slow one-by-one if everything explodes
        pass

    # Fallback: Parallel Single Calls (Original method, robust but slower)
    workers = min(MAX_TRANSLATE_WORKERS, len(segments))
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futures = [ex.submit(_translate_one, seg, target_lang) for seg in segments]
        done_count = 0
        for f in as_completed(futures):
            f.result()
            done_count += 1
            if done_count % 5 == 0:
                _update_prog(done_count)
                
    return segments

def synthesize_segment(text, voice_id, api_key):
    """Call ElevenLabs API for a single snippet of text."""
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    headers = {
        "Accept": "audio/mpeg",
        "Content-Type": "application/json",
        "xi-api-key": api_key
    }
    data = {
        "text": text,
        "model_id": "eleven_multilingual_v2",
        "voice_settings": {
            "stability": 0.5,
            "similarity_boost": 0.75
        }
    }
    response = requests.post(url, json=data, headers=headers)
    if response.status_code == 200:
        return response.content
    else:
        print(f"[ERROR] ElevenLabs failed: {response.text}")
        return None


async def _edge_tts_save(text: str, voice_name: str, output_path: str):
    """Run Edge TTS and save to file (async)."""
    try:
        import edge_tts
        communicate = edge_tts.Communicate(text, voice_name)
        await communicate.save(output_path)
    except Exception as e:
        print(f"[ERROR] Edge TTS failed: {e}")
        raise


def synthesize_segment_free(text: str, target_lang: str, voice_type: str) -> bytes | None:
    """Synthesize one segment using free Edge TTS (male or female voice)."""
    locale = LANG_TO_EDGE_LOCALE.get(target_lang, DEFAULT_EDGE_LOCALE)
    voices = EDGE_TTS_VOICES.get(locale, EDGE_TTS_VOICES[DEFAULT_EDGE_LOCALE])
    voice_name = voices.get(voice_type, voices["female"])
    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
        tmp_path = f.name
    try:
        asyncio.run(_edge_tts_save(text, voice_name, tmp_path))
        with open(tmp_path, "rb") as f:
            return f.read()
    except Exception as e:
        print(f"[ERROR] Free TTS failed: {e}")
        return None
    finally:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)


def _synth_one_segment(
    idx: int,
    seg: dict,
    voice_provider: str,
    voice_id: str | None,
    api_key: str | None,
    free_voice: str,
    target_lang: str,
) -> tuple[int, int, bytes | None]:
    """Synthesize one segment (for parallel execution). Returns (index, start_ms, audio_bytes)."""
    text = seg.get("translated_text") or seg.get("text", "")
    if not text:
        return idx, int(seg["start"] * 1000), None
    if voice_provider == "free":
        content = synthesize_segment_free(text, target_lang, free_voice)
    else:
        content = synthesize_segment(text, voice_id, api_key) if voice_id and api_key else None
    return idx, int(seg["start"] * 1000), content


def _trim_generated_audio(audio_seg: AudioSegment, db_threshold=-50.0, chunk_ms=10) -> AudioSegment:
    """Trim silence from start and end of TTS audio to fix synchronization lag."""
    if len(audio_seg) == 0:
        return audio_seg
        
    def _detect_leading_silence(sound, silence_threshold=-50.0, chunk_size=10):
        trim_ms = 0 # ms
        while trim_ms < len(sound) and sound[trim_ms:trim_ms+chunk_size].dBFS < silence_threshold:
            trim_ms += chunk_size
        return trim_ms

    start_trim = _detect_leading_silence(audio_seg, db_threshold, chunk_ms)
    end_trim = _detect_leading_silence(audio_seg.reverse(), db_threshold, chunk_ms)
    
    duration = len(audio_seg)
    trimmed = audio_seg[start_trim:duration-end_trim]
    if len(trimmed) == 0:
        return audio_seg # Don't return empty if it was all silence (buggy TTS?), keep original
    return trimmed


def create_dubbed_audio(
    segments,
    output_path,
    original_duration_ms,
    voice_provider: str = "elevenlabs",
    voice_id: str | None = None,
    api_key: str | None = None,
    free_voice: str = "female",
    target_lang: str = "en",
    progress_callback: callable = None,
):
    """
    Synthesize segments and place them in a single audio track (parallel TTS for speed).
    progress_callback(current, total) is called as segments complete (for live progress).
    """
    full_audio = AudioSegment.silent(duration=original_duration_ms)
    total = len(segments)
    workers = min(MAX_TTS_WORKERS, total)
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futures = [
            ex.submit(
                _synth_one_segment,
                i,
                seg,
                voice_provider,
                voice_id,
                api_key,
                free_voice,
                target_lang,
            )
            for i, seg in enumerate(segments)
        ]
        results = []
        done = 0
        for f in as_completed(futures):
            try:
                idx, start_ms, content = f.result()
                if content:
                    results.append((idx, start_ms, content))
            except Exception as e:
                print(f"[TTS] Segment failed: {e}")
            done += 1
            if progress_callback:
                try:
                    progress_callback(done, total)
                except Exception:
                    pass
    # Overlay in order by start time; fit each segment to original timeframe for better sync
    # Sort results by index to match segments list
    results = {r[0]: r[2] for r in results if r[2]} # idx -> content
    
    # Process strictly in order to manage gaps
    for idx, seg_info in enumerate(segments):
        content = results.get(idx)
        if not content:
            continue
            
        try:
            seg_audio = AudioSegment.from_file(io.BytesIO(content), format="mp3")
        except Exception:
            continue
            
        # 1. Trim silence from TTS result (Crucial for sync!)
        seg_audio = _trim_generated_audio(seg_audio)
        if len(seg_audio) == 0: continue

        start_time = seg_info["start"]
        end_time = seg_info["end"]
        start_ms = int(start_time * 1000)
        
        # Calculate available duration until next segment starts
        next_start = segments[idx+1]["start"] if idx + 1 < len(segments) else (original_duration_ms / 1000.0)
        
        # We target the original duration of speech
        target_duration_ms = int((end_time - start_time) * 1000)
        
        # But we can allow bleeding into silence up to next segment
        gap_to_next_ms = int((next_start - start_time) * 1000)
        
        # Hard limit: Don't cross into next segment. Soft limit: Try to fit original duration.
        # Allow expansion up to 20% into silence buffer or max 1.5s extra
        # allowed_duration_ms = min(gap_to_next_ms, int(target_duration_ms * 1.5))
        # Wait, if gap is huge, we don't want to speak slowly. We want to speak at normal pace but stop before next.
        # If tts is fast, let it be fast. If tts is slow, speed it up to fit GAP.
        
        current_ms = len(seg_audio)
        
        if current_ms > gap_to_next_ms:
            # Must speed up to avoid overlap
            ratio = current_ms / gap_to_next_ms
            # Cap speedup at 2.5x (chipmunk limit), if more needed, we might have to cut or let it overlap slightly if really needed (better than cutting words)
            # User wants "timing perfect", avoiding overlap is key.
            speed = max(1.0, min(2.5, ratio))
            if speed > 1.01:
                # Use speedup (time stretch)
                seg_audio = seg_audio.speedup(playback_speed=speed)
        
        # Check if it still overruns target duration significantly (lip sync issue)
        # If we fit in the gap but are much longer than original lip movement, it looks weird.
        # Try to speed up to fit original duration roughly, with some tolerance.
        current_ms_new = len(seg_audio)
        if current_ms_new > (target_duration_ms + 400): # 400ms tolerance
            # Just a gentle speedup to try and match lips better, if we aren't already sped up too much
            ratio_lip = current_ms_new / target_duration_ms
            # Don't go crazy if we already sped up.
            # Total cumulative speedup?
            # Let's apply a "lip sync correction" if feasible
            if ratio_lip < 1.4: # Only enforce if it's close-ish
                seg_audio = seg_audio.speedup(playback_speed=ratio_lip)

        full_audio = full_audio.overlay(seg_audio, position=start_ms)
        
    full_audio.export(output_path, format="mp3")


def _download_video_robust(url: str, output_dir: str, progress_callback: callable = None) -> tuple[bool, str | None]:
    """
    Download video using the robust `video_downloader` module (pytubefix + yt-dlp).
    Finds and returns the downloaded file path.
    """
    try:
        import video_downloader as vd
        
        if progress_callback:
            progress_callback("Starting download (pytubefix/yt-dlp)…", 5)
            
        # Use video_downloader's logic
        # It handles pytubefix fallback internally
        success, err = vd.download_video(
            url=url,
            output_dir=output_dir,
            quality="best", # We want good quality for dubbing (or at least decent)
            audio_only=False, # We need video too
            noplaylist=True
        )
        
        if not success:
            print(f"[Dubbing] Download failed: {err}")
            return False, None
            
        if progress_callback:
            progress_callback("Download finished, processing…", 20)

        # Locate the new file
        # video_downloader saves to output_dir with title. We need to find the most recent file or just any video file.
        files = [f for f in Path(output_dir).iterdir() if f.is_file()]
        # Filter for video extensions
        vid_exts = {".mp4", ".mkv", ".webm", ".mov", ".avi"}
        videos = [f for f in files if f.suffix.lower() in vid_exts]
        
        if not videos:
            return False, None
            
        # If multiple, assume the largest/newest? 
        # Since we use a unique temp dir for dubbing task, any video there is THE video.
        final_path = str(videos[0])
        return True, final_path

    except Exception as e:
        print(f"[Dubbing] Download robust failed: {e}")
        return False, None


def run_dubbing(
    video_path,
    target_lang,
    output_video_path,
    voice_provider: str = "elevenlabs",
    voice_id: str | None = None,
    api_key: str | None = None,
    free_voice: str = "female",
    youtube_url: str | None = None,
    progress_callback: callable = None,
    groq_api_key: str | None = None,
):
    """
    Main pipeline to dub the video.
    progress_callback(message: str, percent: int) is called for live progress (0-100).
    """
    def _progress(msg: str, pct: int):
        if progress_callback:
            try:
                progress_callback(msg, pct)
            except Exception:
                pass

    work_id = str(uuid.uuid4())
    temp_dir = Path("temp") / work_id
    temp_dir.mkdir(parents=True, exist_ok=True)

    orig_audio = temp_dir / "orig.mp3"
    dubbed_audio = temp_dir / "dubbed.mp3"
    segments = []
    orig_lang = "en"
    duration_ms = 0
    actual_video_path = video_path

    try:
        _progress("Starting…", 2)
        if youtube_url and _extract_youtube_video_id(youtube_url):
            # Path 1: YouTube — fetch transcript and download video in parallel (faster)
            video_id = _extract_youtube_video_id(youtube_url)
            video_file = temp_dir / "video.mp4"
            _progress("Downloading video & fetching transcript…", 5)
            download_ok = [False]
            sub_file_found = [None]
            transcript_result = [None]

            def _download():
                # Use robust downloader (video_downloader.py)
                ok, path = _download_video_robust(youtube_url, str(temp_dir), progress_callback=_progress)
                download_ok[0] = ok
                if path:
                    import shutil
                    try:
                        shutil.move(path, str(video_file))
                    except: pass
                
            def _fetch_transcript():
                # Use robust metadata_scraper logic (reuses same logic as Detail tab)
                try:
                    meta = ms.scrape_metadata(youtube_url)
                    if meta and "transcript_segments" in meta:
                        transcript_result[0] = (meta["transcript_segments"], "en")
                except Exception as e:
                    print(f"[Dubbing] Metadata Scraper Transcript failed: {e}")

            with ThreadPoolExecutor(max_workers=2) as ex:
                f1 = ex.submit(_download)
                f2 = ex.submit(_fetch_transcript)
                f1.result()
                f2.result()
            
            if not download_ok[0]:
                raise RuntimeError("Failed to download YouTube video.")
            actual_video_path = str(video_file)
            
            # 1. Try API transcript (from metadata_scraper)
            res = transcript_result[0]
            if res and res[0]:
                segments, orig_lang = res
                _progress("Transcript obtained from Metadata Scraper.", 20)
            else:
                _progress("No keys found in transcript; will transcribe locally.", 20)
                segments = None

            _progress("Extracting audio…", 25)
            extract_audio(actual_video_path, str(orig_audio))
            orig_seg = AudioSegment.from_file(str(orig_audio))
            duration_ms = len(orig_seg)
            
            # 3. Fallback to ASR (Groq / Vosk / Whisper)
            if not segments:
                   _progress("Transcribing (Groq word-level…)…" if groq_api_key else "Transcribing (Vosk/Whisper)…", 30)
                   groq_segs, groq_lang = transcribe_audio(str(orig_audio), prefer_vosk=not groq_api_key, groq_api_key=groq_api_key or "")
                   if groq_segs:
                       segments, orig_lang = groq_segs, groq_lang or orig_lang
            
            orig_lang = orig_lang or "en"
            _progress("Transcript processing done.", 35)
        else:
            # Path 2: Uploaded file
            if not actual_video_path or not os.path.isfile(actual_video_path):
                raise FileNotFoundError("Video file not found. Provide a YouTube URL or upload a file.")
            _progress("Extracting audio…", 5)
            extract_audio(actual_video_path, str(orig_audio))
            orig_seg = AudioSegment.from_file(str(orig_audio))
            duration_ms = len(orig_seg)
            _progress("Transcribing (Groq / Vosk / Whisper)…", 15)
            segments, orig_lang = transcribe_audio(str(orig_audio), groq_api_key=groq_api_key or "")
            orig_lang = orig_lang or "en"
            _progress("Transcript ready.", 25)

        if target_lang == "auto" or not target_lang:
            target_lang = orig_lang
        if target_lang != orig_lang:
            _progress(f"Translating to {target_lang}…", 30)
            # Pass Groq Key for translation
            segments = translate_segments(
                segments, 
                target_lang, 
                groq_api_key=groq_api_key, 
                progress_callback=_progress,
                start_pct=30,
                end_pct=45
            )
        else:
            for seg in segments:
                seg["translated_text"] = seg.get("text", "")
        _progress("Translation done.", 45)

        _progress("Synthesizing voice…", 50)
        create_dubbed_audio(
            segments,
            str(dubbed_audio),
            duration_ms,
            voice_provider=voice_provider,
            voice_id=voice_id,
            api_key=api_key,
            free_voice=free_voice,
            target_lang=target_lang,
            progress_callback=lambda cur, total: _progress(f"Synthesizing {cur}/{total}…", 50 + int(40 * cur / max(1, total))),
        )
        _progress("Voice synthesis done.", 90)

        _progress("Merging audio tracks…", 92)
        if not segments:
            raise RuntimeError("No transcription segments; transcription failed. For YouTube, ensure the video has captions.")
        if not os.path.isfile(str(dubbed_audio)) or os.path.getsize(str(dubbed_audio)) < 100:
            raise RuntimeError("Dubbed audio was not created; synthesis may have failed.")
        cmd_two_track = [
            "ffmpeg", "-y", "-threads", "0",
            "-i", actual_video_path,
            "-i", str(dubbed_audio),
            "-map", "0:v:0",
            "-map", "0:a:0",
            "-map", "1:a:0",
            "-c:v", "copy",
            "-c:a", "aac",
            "-metadata:s:a:0", "title=Original",
            "-metadata:s:a:1", f"title=Dubbed ({target_lang})",
            output_video_path
        ]
        r = subprocess.run(cmd_two_track, capture_output=True, text=True, timeout=600)
        if r.returncode != 0:
            # Fallback: video has no audio stream — merge only video + dubbed
            cmd_one_track = [
                "ffmpeg", "-y", "-threads", "0",
                "-i", actual_video_path,
                "-i", str(dubbed_audio),
                "-map", "0:v:0",
                "-map", "1:a:0",
                "-c:v", "copy",
                "-c:a", "aac",
                "-metadata:s:a:0", f"title=Dubbed ({target_lang})",
                output_video_path
            ]
            r2 = subprocess.run(cmd_one_track, capture_output=True, text=True, timeout=600)
            if r2.returncode != 0:
                err = (r2.stderr or r2.stdout or r.stderr or r.stdout or "")[-800:]
                raise RuntimeError(f"FFmpeg merge failed: {err}")
        _progress("Complete.", 100)
        return True, None
    except Exception as e:
        print(f"[ERROR] Dubbing failed: {e}")
        return False, str(e)
    finally:
        import shutil
        shutil.rmtree(temp_dir, ignore_errors=True)

if __name__ == "__main__":
    # Test script if called directly
    pass
