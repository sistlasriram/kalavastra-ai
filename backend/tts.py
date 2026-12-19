"""Cached multilingual Text-to-Speech (Telugu & English) using Google Gemini TTS with fallback."""

import base64
import hashlib
import io
import json
import os
import re
import urllib.parse
import urllib.request
import wave
from pathlib import Path
from typing import List, Tuple

BASE_DIR = Path(__file__).resolve().parent.parent
TTS_CACHE_DIR = BASE_DIR / "data" / "tts_cache"
MAX_CHUNK_LEN = 180


def _get_gemini_api_key() -> str:
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if key:
        return key
    env_file = BASE_DIR / ".env"
    if env_file.is_file():
        try:
            for line in env_file.read_text(encoding="utf-8").splitlines():
                stripped = line.strip()
                if not stripped or stripped.startswith("#"):
                    continue
                if stripped.startswith("GEMINI_API_KEY="):
                    return stripped.split("=", 1)[1].strip().strip('"').strip("'")
        except OSError:
            return ""
    return ""


def _pcm_to_wav(pcm_bytes: bytes, sample_rate: int = 24000, channels: int = 1, sample_width: int = 2) -> bytes:
    """Wrap raw 16-bit PCM audio from Gemini TTS in a standard WAV container."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(channels)
        wf.setsampwidth(sample_width)
        wf.setframerate(sample_rate)
        wf.writeframes(pcm_bytes)
    return buf.getvalue()


def _synthesize_gemini_tts(text: str, target_lang: str, api_key: str) -> Tuple[bytes, str]:
    """Synthesize realistic Telugu or English speech via Google Gemini 3.8 TTS."""
    voice_name = "Aoede" if target_lang == "te" else "Kore"
    lang_hint = "natural warm Telugu" if target_lang == "te" else "natural warm Indian English"
    prompt = f"Speak clearly and naturally in {lang_hint}: {text}"

    last_err: Exception = ValueError("Gemini TTS unavailable")
    for model in ("gemini-3.8-flash-tts", "gemini-3.8-flash-lite-tts"):
        endpoint = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "responseModalities": ["AUDIO"],
                "speechConfig": {
                    "voiceConfig": {
                        "prebuiltVoiceConfig": {
                            "voiceName": voice_name,
                        }
                    }
                },
            },
        }
        req = urllib.request.Request(
            endpoint,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=14) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            parts = data["candidates"][0]["content"]["parts"]
            inline = next((p["inlineData"] for p in parts if "inlineData" in p), None)
            if not inline or not inline.get("data"):
                continue

            raw_bytes = base64.b64decode(inline["data"])
            mime = (inline.get("mimeType") or "audio/L16;rate=24000").lower()
            if "wav" in mime:
                return raw_bytes, "audio/wav"
            if "mp3" in mime or "mpeg" in mime:
                return raw_bytes, "audio/mpeg"

            rate_match = re.search(r"rate=(\d+)", mime)
            sample_rate = int(rate_match.group(1)) if rate_match else 24000
            return _pcm_to_wav(raw_bytes, sample_rate=sample_rate), "audio/wav"
        except Exception as exc:
            last_err = exc
            continue
    raise last_err


def _split_text_chunks(text: str, max_len: int = MAX_CHUNK_LEN) -> List[str]:
    """Split text along sentence/clause boundaries so each TTS request stays short."""
    cleaned = re.sub(r"\s+", " ", (text or "").strip())
    if not cleaned:
        return []
    if len(cleaned) <= max_len:
        return [cleaned]

    parts = re.split(r"(?<=[.!?।,])\s+", cleaned)
    chunks: List[str] = []
    current = ""
    for part in parts:
        if len(part) > max_len:
            words = part.split(" ")
            for word in words:
                if len(current) + len(word) + 1 <= max_len:
                    current = f"{current} {word}".strip()
                else:
                    if current:
                        chunks.append(current)
                    current = word[:max_len]
        elif len(current) + len(part) + 1 <= max_len:
            current = f"{current} {part}".strip()
        else:
            if current:
                chunks.append(current)
            current = part
    if current:
        chunks.append(current)
    return chunks


def _normalize_for_speech(text: str, target_lang: str) -> str:
    """Normalize currency, units, and UI symbols into natural spoken Telugu or English."""
    cleaned = text or ""
    # Strip decorative UI symbols / emojis so speech sounds natural
    cleaned = re.sub(r"[•🔔🧵📍👤🎙️🔊🔇✓✕×📦★🎨👗⚡]+", " ", cleaned)
    # Remove commas inside formatted numbers (e.g., 8,450 -> 8450)
    cleaned = re.sub(r"(?<=\d),(?=\d)", "", cleaned)
    if target_lang == "te":
        cleaned = re.sub(r"₹\s*(\d+(?:\.\d+)?)", r"\1 రూపాయలు", cleaned)
        cleaned = cleaned.replace("₹", " రూపాయలు ")
        cleaned = re.sub(r"\b(\d+(?:\.\d+)?)\s*cm\b", r"\1 సెంటీమీటర్లు", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
    else:
        cleaned = re.sub(r"₹\s*(\d+(?:\.\d+)?)", r"\1 rupees", cleaned)
        cleaned = cleaned.replace("₹", " rupees ")
        cleaned = re.sub(r"\b(\d+(?:\.\d+)?)\s*cm\b", r"\1 centimeters", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:700]


def synthesize_tts_audio(text: str, lang: str = "te") -> Tuple[bytes, str]:
    """Synthesize and cache speech audio (Google Gemini TTS when configured, else MP3 fallback)."""
    target_lang = "te" if (lang or "").lower().startswith("te") else "en"
    cleaned = _normalize_for_speech(text, target_lang)
    if not cleaned:
        raise ValueError("Empty TTS text")

    TTS_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    api_key = _get_gemini_api_key()

    if api_key:
        gem_key = hashlib.sha256(f"gemini:{target_lang}:{cleaned}".encode("utf-8")).hexdigest()
        gem_file = TTS_CACHE_DIR / f"{gem_key}.wav"
        if gem_file.is_file() and gem_file.stat().st_size > 0:
            return gem_file.read_bytes(), "audio/wav"
        try:
            audio_bytes, mime_type = _synthesize_gemini_tts(cleaned, target_lang, api_key)
            if audio_bytes:
                ext = "wav" if mime_type == "audio/wav" else "mp3"
                (TTS_CACHE_DIR / f"{gem_key}.{ext}").write_bytes(audio_bytes)
                return audio_bytes, mime_type
        except Exception:
            pass

    cache_key = hashlib.sha256(f"{target_lang}:{cleaned}".encode("utf-8")).hexdigest()
    cache_file = TTS_CACHE_DIR / f"{cache_key}.mp3"

    if cache_file.is_file() and cache_file.stat().st_size > 0:
        return cache_file.read_bytes(), "audio/mpeg"

    chunks = _split_text_chunks(cleaned)
    audio_parts: List[bytes] = []
    for chunk in chunks:
        q = urllib.parse.quote(chunk)
        url = f"https://translate.google.com/translate_tts?ie=UTF-8&client=tw-ob&tl={target_lang}&q={q}"
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Referer": "https://translate.google.com/",
            },
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            audio_parts.append(resp.read())

    combined = b"".join(audio_parts)
    if combined:
        cache_file.write_bytes(combined)
    return combined, "audio/mpeg"


def synthesize_tts_mp3(text: str, lang: str = "te") -> bytes:
    """Backward-compatible wrapper returning synthesized TTS audio bytes."""
    audio_bytes, _ = synthesize_tts_audio(text, lang)
    return audio_bytes
